"""
Options Provider - Options flow analysis and unusual activity detection
Supports: Polygon options API, Alpha Vantage options data
"""

import logging
import asyncio
import aiohttp
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone, timedelta
import numpy as np

from .interfaces import OptionContract
from ..config.settings import Settings

logger = logging.getLogger(__name__)

class OptionsProvider:
    """
    Options data provider with flow analysis capabilities
    """
    
    def __init__(self):
        self.settings = Settings()
        
    async def get_options_chain(self, symbol: str, expiry_date: Optional[datetime] = None) -> List[OptionContract]:
        """
        Fetch options chain data
        """
        try:
            async with aiohttp.ClientSession() as session:
                # Try Polygon first, then Alpha Vantage
                contracts = []
                
                if self.settings.POLYGON_API_KEY:
                    contracts = await self._fetch_polygon_options(session, symbol, expiry_date)
                
                if not contracts and hasattr(self.settings, 'ALPHA_VANTAGE_API_KEY'):
                    contracts = await self._fetch_alpha_vantage_options(session, symbol)
                
                logger.info(f"Retrieved {len(contracts)} option contracts for {symbol}")
                return contracts
                
        except Exception as e:
            logger.error(f"Options chain fetch failed for {symbol}: {e}")
            return []
    
    async def _fetch_polygon_options(self, session: aiohttp.ClientSession,
                                   symbol: str, expiry_date: Optional[datetime] = None) -> List[OptionContract]:
        """
        Fetch options data from Polygon API
        """
        try:
            # Get options tickers first
            params = {
                'underlying_ticker': symbol,
                'apikey': self.settings.POLYGON_API_KEY
            }
            
            if expiry_date:
                params['expiration_date'] = expiry_date.strftime('%Y-%m-%d')
            
            url = "https://api.polygon.io/v3/reference/options/contracts"
            
            contracts = []
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    for item in data.get('results', [])[:100]:  # Limit to avoid rate limits
                        try:
                            # Parse option symbol
                            option_ticker = item.get('ticker', '')
                            
                            # Get option details
                            option_details = await self._fetch_polygon_option_details(
                                session, option_ticker
                            )
                            
                            if option_details:
                                contracts.append(option_details)
                                
                        except Exception as e:
                            logger.warning(f"Failed to parse option {item}: {e}")
                            continue
                            
                        # Rate limiting
                        await asyncio.sleep(0.1)
                
                return contracts
                
        except Exception as e:
            logger.error(f"Polygon options fetch failed: {e}")
            return []
    
    async def _fetch_polygon_option_details(self, session: aiohttp.ClientSession,
                                          option_ticker: str) -> Optional[OptionContract]:
        """
        Fetch detailed option data from Polygon
        """
        try:
            params = {
                'apikey': self.settings.POLYGON_API_KEY
            }
            
            # Get option details
            url = f"https://api.polygon.io/v2/aggs/ticker/{option_ticker}/prev"
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    if data.get('results'):
                        result = data['results'][0]
                        
                        # Parse option ticker to extract details
                        # Format: AAPL241115C00150000 (symbol + expiry + type + strike)
                        parsed = self._parse_option_ticker(option_ticker)
                        if not parsed:
                            return None
                        
                        return OptionContract(
                            symbol=parsed['symbol'],
                            strike=parsed['strike'],
                            expiry=parsed['expiry'],
                            option_type=parsed['option_type'],
                            last_price=result.get('c', 0),
                            bid=0,  # Not available in this endpoint
                            ask=0,  # Not available in this endpoint
                            volume=result.get('v', 0),
                            open_interest=0,  # Would need separate call
                            implied_volatility=0  # Would need separate call
                        )
            
            return None
            
        except Exception as e:
            logger.warning(f"Failed to fetch option details for {option_ticker}: {e}")
            return None
    
    def _parse_option_ticker(self, ticker: str) -> Optional[Dict[str, Any]]:
        """
        Parse Polygon option ticker format
        Example: AAPL241115C00150000
        """
        try:
            # Extract symbol (everything before date)
            import re
            
            # Match pattern: SYMBOL + YYMMDD + C/P + STRIKE
            match = re.match(r'^([A-Z]+)(\d{6})([CP])(\d{8})$', ticker)
            if not match:
                return None
            
            symbol = match.group(1)
            date_str = match.group(2)
            option_type = 'call' if match.group(3) == 'C' else 'put'
            strike_str = match.group(4)
            
            # Parse expiry date (YYMMDD)
            year = 2000 + int(date_str[:2])
            month = int(date_str[2:4])
            day = int(date_str[4:6])
            expiry = datetime(year, month, day, tzinfo=timezone.utc)
            
            # Parse strike (8 digits, divide by 1000)
            strike = int(strike_str) / 1000
            
            return {
                'symbol': symbol,
                'expiry': expiry,
                'option_type': option_type,
                'strike': strike
            }
            
        except Exception as e:
            logger.warning(f"Failed to parse option ticker {ticker}: {e}")
            return None
    
    async def _fetch_alpha_vantage_options(self, session: aiohttp.ClientSession,
                                         symbol: str) -> List[OptionContract]:
        """
        Fetch options data from Alpha Vantage (fallback)
        """
        # Alpha Vantage options API is limited, placeholder implementation
        logger.info("Alpha Vantage options fetch not fully implemented")
        return []
    
    async def analyze_unusual_activity(self, contracts: List[OptionContract],
                                     symbol: str) -> Dict[str, Any]:
        """
        Analyze options flow for unusual activity
        """
        if not contracts:
            return self._empty_flow_analysis()
        
        try:
            # Calculate metrics
            total_call_volume = sum(c.volume for c in contracts if c.option_type == 'call')
            total_put_volume = sum(c.volume for c in contracts if c.option_type == 'put')
            
            # Put/Call ratio
            pcr = total_put_volume / total_call_volume if total_call_volume > 0 else 0
            
            # Find high-volume contracts
            volumes = [c.volume for c in contracts]
            high_volume_threshold = np.percentile(volumes, 95) if volumes else 0
            
            unusual_contracts = [c for c in contracts if c.volume > high_volume_threshold]
            
            # Analyze by expiry
            expiry_analysis = self._analyze_by_expiry(contracts)
            
            # Strike concentration
            strike_analysis = self._analyze_strike_concentration(contracts)
            
            return {
                'put_call_ratio': pcr,
                'total_call_volume': total_call_volume,
                'total_put_volume': total_put_volume,
                'unusual_contracts': len(unusual_contracts),
                'expiry_analysis': expiry_analysis,
                'strike_analysis': strike_analysis,
                'flow_sentiment': self._calculate_flow_sentiment(pcr, unusual_contracts)
            }
            
        except Exception as e:
            logger.error(f"Options flow analysis failed: {e}")
            return self._empty_flow_analysis()
    
    def _analyze_by_expiry(self, contracts: List[OptionContract]) -> Dict[str, Any]:
        """
        Analyze options activity by expiry date
        """
        expiry_data = {}
        
        for contract in contracts:
            expiry_key = contract.expiry.strftime('%Y-%m-%d')
            
            if expiry_key not in expiry_data:
                expiry_data[expiry_key] = {
                    'call_volume': 0,
                    'put_volume': 0,
                    'total_volume': 0
                }
            
            if contract.option_type == 'call':
                expiry_data[expiry_key]['call_volume'] += contract.volume
            else:
                expiry_data[expiry_key]['put_volume'] += contract.volume
                
            expiry_data[expiry_key]['total_volume'] += contract.volume
        
        return expiry_data
    
    def _analyze_strike_concentration(self, contracts: List[OptionContract]) -> Dict[str, Any]:
        """
        Analyze strike price concentration
        """
        strike_data = {}
        
        for contract in contracts:
            strike = contract.strike
            
            if strike not in strike_data:
                strike_data[strike] = {
                    'call_volume': 0,
                    'put_volume': 0,
                    'total_volume': 0
                }
            
            if contract.option_type == 'call':
                strike_data[strike]['call_volume'] += contract.volume
            else:
                strike_data[strike]['put_volume'] += contract.volume
                
            strike_data[strike]['total_volume'] += contract.volume
        
        # Find max volume strikes
        max_volume_strike = max(strike_data.keys(), 
                               key=lambda k: strike_data[k]['total_volume']) if strike_data else 0
        
        return {
            'strike_distribution': strike_data,
            'max_volume_strike': max_volume_strike
        }
    
    def _calculate_flow_sentiment(self, pcr: float, unusual_contracts: List[OptionContract]) -> str:
        """
        Calculate overall options flow sentiment
        """
        if pcr > 1.2:
            return "bearish"
        elif pcr < 0.8:
            return "bullish"
        else:
            return "neutral"
    
    def _empty_flow_analysis(self) -> Dict[str, Any]:
        """
        Return empty analysis structure
        """
        return {
            'put_call_ratio': 0,
            'total_call_volume': 0,
            'total_put_volume': 0,
            'unusual_contracts': 0,
            'expiry_analysis': {},
            'strike_analysis': {},
            'flow_sentiment': 'neutral'
        }
