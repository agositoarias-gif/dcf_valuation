import yfinance as yf
import pandas as pd

def get_fcf(ticker):
    try:
        cashflow = stock.cashflow
        if cashflow.empty:
            raise ValueError("No se encontraron datos de flujo de caja.")

        # Tomamos la columna más reciente (index 0)
        most_recent_cf = cashflow.iloc[:, 0]
        
        # Diferentes versiones de yfinance llaman a esto de formas distintas
        ocf = most_recent_cf.get('Operating Cash Flow') or most_recent_cf.get('Total Cash From Operating Activities')
        capex = most_recent_cf.get('Capital Expenditure') or most_recent_cf.get('Capital Expenditures')
        
        if ocf is None or capex is None:
             # Fallback: a veces el CapEx no está explícito, intentamos buscarlo como 'Purchase Of PPE'
             capex = most_recent_cf.get('Purchase Of PPE', 0)
        
        # Nota: En contabilidad, el CapEx es una SALIDA de dinero, así que suele venir negativo.
        # FCF = OCF + CapEx (ej: 100 + (-20) = 80)
        fcf_ttm = ocf + capex
        
    except Exception as e:
        print(f"⚠️ Advertencia: No se pudo calcular el FCF exacto ({e}).")
        fcf_ttm = 0

def get_company_data(ticker):
    """
    Descarga datos financieros actuales de la empresa usando yfinance.
    
    Args:
        ticker (str): Símbolo de la empresa (ej. 'AAPL', 'MSFT', 'GOOGL').
        
    Returns:
        dict: Diccionario con los datos limpios necesarios para el DCF.
    """
    print(f"📥 Descargando datos para {ticker} desde Yahoo Finance...")
    stock = yf.Ticker(ticker)
    
    # 1. Obtener información general (Perfil, Precio, Deuda)
    # yfinance a veces falla en devolver 'info', así que es bueno manejarlo con cuidado
    info = stock.info
    
    # Datos de mercado
    current_price = info.get('currentPrice') or info.get('regularMarketPreviousClose')
    shares_outstanding = info.get('sharesOutstanding')
    beta = info.get('beta', 1.0) # Si no hay beta, asumimos 1 (riesgo de mercado promedio)
    
    # Datos de Balance (para pasar de Enterprise Value a Equity Value)
    total_debt = info.get('totalDebt', 0)
    cash_and_equivalents = info.get('totalCash', 0)
    net_debt = total_debt - cash_and_equivalents
    
    # 2. Calcular Free Cash Flow (FCF)
    # FCF = Flujo de Caja Operativo + CapEx (CapEx suele ser negativo)
    
    fcf_ttm = get_fcf(ticker)

    # 3. Calcular Cost of Debt (Interest Expense / Total Debt)
    cost_of_debt = None
    try:
        # Obtener estados financieros
        income_stmt = ticker_obj.income_stmt
        balance_sheet = ticker_obj.balance_sheet
        
        # 1. Obtener Gastos por Intereses (Interest Expense)
        # yfinance a veces lo llama 'Interest Expense' o 'Interest Expense Non Operating'
        # Tomamos el valor más reciente (columna 0)
        interest_expense = income_stmt.loc['Interest Expense'].iloc[0]
        
        # A veces viene negativo, lo queremos positivo
        interest_expense = abs(interest_expense)
        
        # 2. Obtener Deuda Total
        total_debt = balance_sheet.loc['Total Debt'].iloc[0]
        
        if total_debt == 0:
            cost_of_debt =  0.0 # Empresa sin deuda
            
        # 3. Calcular Cost of Debt Pre-Tax
        cost_of_debt_pre_tax = interest_expense / total_debt
        
        # 4. Calcular Tasa Impositiva Efectiva (Tax Rate)
        # Tax Rate = Tax Provision / Pretax Income
        tax_provision = income_stmt.loc['Tax Provision'].iloc[0]
        pretax_income = income_stmt.loc['Pretax Income'].iloc[0]
        
        if pretax_income != 0:
            effective_tax_rate = tax_provision / pretax_income
        else:
            effective_tax_rate = 0.21 # Default USA corporate tax rate
            
        # Limpieza de datos: A veces el tax rate sale negativo o enorme por ajustes contables
        # Lo limitamos a un rango razonable (0% a 40%) o usamos el default
        if effective_tax_rate < 0 or effective_tax_rate > 0.5:
            effective_tax_rate = 0.21
            
        # 5. Calcular Cost of Debt After-Tax
        cost_of_debt_after_tax = cost_of_debt_pre_tax * (1 - effective_tax_rate)
        
        cost_of_debt =  cost_of_debt_after_tax

    except Exception as e:
        print(f"⚠️ No se pudo calcular Cost of Debt: {e}")
        cost_of_debt = 0.05
        # Retorno de seguridad (un 5% es razonable para deuda corporativa actual)
        
    # 4. Obtener Tax Rate (Effective Tax Rate)
    tax_rate = None
    try:
        tax_rate = info.get('effectiveTaxRate')
        if tax_rate is None or pd.isna(tax_rate):
            # Fallback: calcular desde income statement si está disponible
            income_stmt = stock.financials
            if not income_stmt.empty:
                most_recent_income = income_stmt.iloc[:, 0]
                tax_provision = most_recent_income.get('Tax Provision')
                pretax_income = most_recent_income.get('Pretax Income')
                
                if tax_provision and pretax_income and pretax_income != 0:
                    tax_rate = abs(tax_provision) / abs(pretax_income)
                    # Verificar que no sea NaN
                    if pd.isna(tax_rate):
                        tax_rate = None
    except Exception as e:
        print(f"⚠️ Advertencia: No se pudo calcular el tax rate ({e}).")

    # 5. Empaquetar todo
    data = {
        "ticker": ticker,
        "current_price": current_price,
        "shares_outstanding": shares_outstanding,
        "market_cap": info.get('marketCap'),
        "beta": beta,
        "industry": info.get('industry', 'Unknown'),
        "sector": info.get('sector', 'Unknown'),
        "currency": info.get('currency', 'USD'),
        
        # Datos financieros calculados
        "fcf_ttm": fcf_ttm,
        "net_debt": net_debt,
        "total_debt": total_debt,
        "cash": cash_and_equivalents,
        "cost_of_debt": cost_of_debt,  # Puede ser None si no se pudo calcular
        "tax_rate": tax_rate  # Puede ser None si no se pudo calcular
    }
    
    return data

# Bloque de prueba: Esto permite probar este archivo solo ejecutando 'python src/data_loader.py'
if __name__ == "__main__":
    test_ticker = "AAPL"
    print(f"--- Probando con {test_ticker} ---")
    datos = get_company_data(test_ticker)
    for k, v in datos.items():
        print(f"{k}: {v}")