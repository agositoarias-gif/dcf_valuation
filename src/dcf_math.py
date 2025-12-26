class DCFValuation:
    """
    Clase para realizar la valoración DCF (Discounted Cash Flow) de una empresa.
    """
    
    def __init__(self, data, risk_free_rate=0.0416, market_premium=0.045, 
                 growth_rates=None, terminal_growth=0.025, periods=5):
        """
        Inicializa el modelo DCF con los datos de la empresa.
        
        Args:
            data (dict): Diccionario con datos financieros de la empresa (debe incluir: cost_of_debt, tax_rate)
            risk_free_rate (float): Tasa libre de riesgo (ej: 0.0416 = 4.17%)
            market_premium (float): Prima de riesgo de mercado (ej: 0.045 = 4.5%)
            growth_rates (list or float): Lista de tasas de crecimiento por año [0.15, 0.12, 0.10, 0.08, 0.06]
                                         o un único número para aplicar a todos los años (ej: 0.10 = 10%)
            terminal_growth (float): Tasa de crecimiento perpetuo (ej: 0.025 = 2.5%)
            periods (int): Número de años a proyectar

            En el diccionario data están todos los datos financieros de la empresa, obtenidos con yfinance
            El resto de argumentos son las asumpciones del modelo
        """
        self.data = data
        self.risk_free_rate = risk_free_rate
        self.market_premium = market_premium
        
        # Si growth_rates es un número, convertirlo a lista
        if growth_rates is None:
            self.growth_rates = [0.05] * periods
        elif isinstance(growth_rates, (int, float)):
            self.growth_rates = [growth_rates] * periods
        else:
            self.growth_rates = growth_rates
            
        # Ajustar períodos según la lista de growth rates
        if len(self.growth_rates) != periods:
            periods = len(self.growth_rates)
            
        self.terminal_growth = terminal_growth
        self.periods = periods
        
        # Resultados calculados
        self.wacc = None
        self.projected_fcf = []
        self.terminal_value = None
        self.enterprise_value = None
        self.equity_value = None
        self.value_per_share = None
    
    def calculate_wacc(self):
        """
        Calcula el WACC (Weighted Average Cost of Capital).
        Fórmula: WACC = (E/V × Re) + (D/V × Rd × (1-Tax))
        
        Returns:
            float: WACC calculado
        """
        # Cost of Equity (Re) usando CAPM
        beta = self.data['beta']
        cost_of_equity = self.risk_free_rate + (beta * self.market_premium)
        
        # Valores de mercado
        market_cap = self.data['market_cap']
        total_debt = self.data['total_debt']
        
        # Si no hay deuda, WACC = Cost of Equity
        if total_debt == 0:
            self.wacc = cost_of_equity
            return self.wacc
        
        # Obtener cost of debt y tax rate desde data (con defaults)
        cost_of_debt = self.data.get('cost_of_debt')
        if cost_of_debt is None:
            cost_of_debt = 0.05  # Default 5%
        
        tax_rate = self.data.get('tax_rate')
        if tax_rate is None:
            tax_rate = 0.21  # Default 21%
        
        # V = E + D
        total_value = market_cap + total_debt
        
        # Pesos
        equity_weight = market_cap / total_value
        debt_weight = total_debt / total_value
        
        # WACC = (E/V × Re) + (D/V × Rd × (1-Tax))
        self.wacc = (equity_weight * cost_of_equity) + \
                    (debt_weight * cost_of_debt * (1 - tax_rate))
        
        return self.wacc
    
    def project_fcf(self):
        """
        Proyecta los flujos de caja libres futuros usando tasas de crecimiento por año.
        
        Returns:
            list: Lista de FCF proyectados para cada período
        """
        fcf_current = self.data['fcf_ttm']
        self.projected_fcf = []
        
        for year in range(self.periods):
            # Aplicar la tasa de crecimiento correspondiente al año
            fcf_current = fcf_current * (1 + self.growth_rates[year])
            self.projected_fcf.append(fcf_current)
        
        return self.projected_fcf
    
    def calculate_terminal_value(self):
        """
        Calcula el valor terminal usando el modelo de crecimiento perpetuo.
        TV = FCF_final * (1 + g) / (WACC - g)
        
        Returns:
            float: Valor terminal
        """
        if not self.projected_fcf:
            self.project_fcf()
        
        if self.wacc is None:
            self.calculate_wacc()
        
        fcf_final = self.projected_fcf[-1]
        self.terminal_value = (fcf_final * (1 + self.terminal_growth)) / \
                              (self.wacc - self.terminal_growth)
        
        return self.terminal_value
    
    def calculate_enterprise_value(self):
        """
        Calcula el Enterprise Value descontando los FCF proyectados y el valor terminal.
        
        Returns:
            float: Enterprise Value
        """
        if not self.projected_fcf:
            self.project_fcf()
        
        if self.wacc is None:
            self.calculate_wacc()
        
        if self.terminal_value is None:
            self.calculate_terminal_value()
        
        # Descontar FCF proyectados
        pv_fcf = sum([fcf / ((1 + self.wacc) ** (i + 1)) 
                      for i, fcf in enumerate(self.projected_fcf)])
        
        # Descontar valor terminal
        pv_terminal = self.terminal_value / ((1 + self.wacc) ** self.periods)
        
        self.enterprise_value = pv_fcf + pv_terminal
        return self.enterprise_value
    
    def calculate_equity_value(self):
        """
        Calcula el Equity Value ajustando por deuda neta.
        Equity Value = Enterprise Value - Net Debt
        
        Returns:
            float: Equity Value
        """
        if self.enterprise_value is None:
            self.calculate_enterprise_value()
        
        net_debt = self.data['net_debt']
        self.equity_value = self.enterprise_value - net_debt
        return self.equity_value
    
    def calculate_value_per_share(self):
        """
        Calcula el valor intrínseco por acción.
        Value per share = Equity Value / Shares Outstanding
        
        Returns:
            float: Valor intrínseco por acción
        """
        if self.equity_value is None:
            self.calculate_equity_value()
        
        shares = self.data['shares_outstanding']
        self.value_per_share = self.equity_value / shares
        return self.value_per_share
    
    def run_full_valuation(self):
        """
        Ejecuta el proceso completo de valoración DCF.
        
        Returns:
            dict: Diccionario con todos los resultados de la valoración
        """
        self.calculate_wacc()
        self.project_fcf()
        self.calculate_terminal_value()
        self.calculate_enterprise_value()
        self.calculate_equity_value()
        self.calculate_value_per_share()
        
        current_price = self.data['current_price']
        upside = ((self.value_per_share - current_price) / current_price) * 100
        
        return {
            'ticker': self.data['ticker'],
            'current_price': current_price,
            'intrinsic_value': self.value_per_share,
            'upside_downside': upside,
            'wacc': self.wacc,
            'enterprise_value': self.enterprise_value,
            'equity_value': self.equity_value,
            'terminal_value': self.terminal_value,
            'projected_fcf': self.projected_fcf
        }
    
    def __str__(self):
        """Representación en string del análisis DCF."""
        if self.value_per_share is None:
            return f"DCF para {self.data['ticker']} (no calculado)"
        
        return f"""
DCF Valuation - {self.data['ticker']}
{'='*50}
Precio actual:        ${self.data['current_price']:.2f}
Valor intrínseco:     ${self.value_per_share:.2f}
Upside/Downside:      {((self.value_per_share - self.data['current_price']) / self.data['current_price'] * 100):.2f}%

Enterprise Value:     ${self.enterprise_value:,.0f}
Equity Value:         ${self.equity_value:,.0f}
WACC:                 {self.wacc*100:.2f}%
"""


# Bloque de prueba
if __name__ == "__main__":
    from data_loader import get_company_data
    
    # Obtener datos de Apple
    data = get_company_data("AAPL")
    
    print(f"\n📊 Datos de entrada:")
    print(f"Beta: {data['beta']}")
    print(f"Market Cap: ${data['market_cap']:,.0f}")
    print(f"Total Debt: ${data['total_debt']:,.0f}")
    print(f"FCF TTM: ${data['fcf_ttm']:,.0f}")
    
    # Crear instancia de DCF con parámetros más razonables
    # Puedes pasar una lista de growth rates decrecientes o un único número
    dcf = DCFValuation(data, 
                       risk_free_rate=0.038,    # ~3.8% (T-bonds actuales)
                       market_premium=0.065,     # 6.5% (más conservador)
                       growth_rates=[0.18, 0.15, 0.12, 0.10, 0.08],  # Tasas decrecientes por año
                       terminal_growth=0.03,     # 3%
                       periods=5)
    
    # Calcular WACC con detalles
    wacc = dcf.calculate_wacc()
    
    # Mostrar componentes del WACC
    beta = data['beta']
    cost_of_equity = 0.038 + (beta * 0.065)  # Usar los mismos parámetros que el DCF
    market_cap = data['market_cap']
    total_debt = data['total_debt']
    total_value = market_cap + total_debt
    equity_weight = market_cap / total_value
    debt_weight = total_debt / total_value
    
    print(f"\n💰 Componentes del WACC:")
    print(f"Cost of Equity (CAPM): {cost_of_equity*100:.2f}%")
    print(f"  = Risk-free (3.8%) + Beta ({beta:.2f}) × Market Premium (6.5%)")
    print(f"Cost of Debt: 5.00%")
    print(f"Tax Rate: 21%")
    print(f"\nPesos:")
    print(f"Equity Weight: {equity_weight*100:.2f}%")
    print(f"Debt Weight: {debt_weight*100:.2f}%")
    print(f"\nWACC Final: {wacc*100:.2f}%")
    
    # Ejecutar valoración completa
    results = dcf.run_full_valuation()
    
    # Mostrar resultados
    print(dcf)
    print("\nFCF Proyectados (con growth rates por año):")
    for i, (fcf, growth) in enumerate(zip(results['projected_fcf'], dcf.growth_rates), 1):
        print(f"  Año {i}: ${fcf:,.0f} (growth: {growth*100:.1f}%)")