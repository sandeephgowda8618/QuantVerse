"""
Perplexity Provider - Structured fundamentals data
Based on working curl example from .env.backup
"""

import aiohttp
import logging
import os
import json
from typing import Optional, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)

class PerplexityProvider:
    """Perplexity provider for structured fundamentals"""
    
    def __init__(self):
        self.api_key = os.getenv('PERPLEXITY_API_KEY')
        if not self.api_key:
            raise ValueError("PERPLEXITY_API_KEY environment variable not set. Please set it in your environment.")
        self.base_url = "https://api.perplexity.ai/chat/completions"
        
    async def get_fundamentals(self, session: aiohttp.ClientSession, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get structured fundamentals from Perplexity
        Based on working example that returns structured JSON
        """
        if not self.api_key:
            logger.error("Perplexity API key not found")
            return None
            
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": "llama-3.1-sonar-small-128k-online",
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a financial data provider. Return ONLY valid JSON with current financial data."
                    },
                    {
                        "role": "user", 
                        "content": f"Get current financial data for {symbol}: stock price, market cap, P/E ratio, analyst rating. Return as JSON with keys: symbol, last_stock_price, market_cap, pe_ratio, analyst_rating"
                    }
                ],
                "max_tokens": 1000,
                "temperature": 0.1,
                "return_citations": False
            }
            
            async with session.post(self.base_url, headers=headers, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    content = data['choices'][0]['message']['content']
                    
                    # Parse JSON from response
                    try:
                        fundamentals = json.loads(content)
                        logger.info(f"Perplexity: Retrieved fundamentals for {symbol}")
                        return fundamentals
                    except json.JSONDecodeError:
                        # Try to extract JSON from text
                        import re
                        json_match = re.search(r'\{.*\}', content, re.DOTALL)
                        if json_match:
                            return json.loads(json_match.group())
                        return None
                else:
                    logger.error(f"Perplexity API error: {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"Perplexity error: {e}")
            return None
