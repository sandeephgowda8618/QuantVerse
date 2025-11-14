#!/usr/bin/env python3
"""
API Provider Test Script - Verify All APIs from .env.backup Examples
Tests each API endpoint with the exact curl commands provided
"""

import asyncio
import aiohttp
import json
import os
from datetime import datetime, timedelta
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class APITester:
    def __init__(self):
        self.results = {}
        
    async def test_tiingo_api(self, session):
        """Test Tiingo API - Example from .env.backup"""
        try:
            api_key = os.getenv("TIINGO_API_KEY")
            
            # Test 1: Daily prices (from your example)
            url = "https://api.tiingo.com/tiingo/daily/GOOG/prices"
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Token {api_key}"
            }
            
            async with session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    logger.info(f"Tiingo Daily: {len(data)} records, sample: {data[0] if data else 'empty'}")
                    self.results['tiingo_daily'] = {'status': 'success', 'count': len(data)}
                else:
                    self.results['tiingo_daily'] = {'status': 'failed', 'code': response.status}
            
            # Test 2: Real-time IEX (from your example)
            url = "https://api.tiingo.com/iex/GOOG"
            async with session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    logger.info(f"Tiingo IEX: {data[0]['ticker']} at ${data[0]['tngoLast']}")
                    self.results['tiingo_iex'] = {'status': 'success', 'price': data[0]['tngoLast']}
                else:
                    self.results['tiingo_iex'] = {'status': 'failed', 'code': response.status}
                    
        except Exception as e:
            logger.error(f"Tiingo test failed: {e}")
            self.results['tiingo'] = {'status': 'error', 'message': str(e)}
    
    async def test_finnhub_api(self, session):
        """Test Finnhub API - Example from .env.backup"""
        try:
            api_key = os.getenv("FINNHUB_API_KEY")
            
            # Test company news
            start_date = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
            end_date = datetime.now().strftime('%Y-%m-%d')
            
            url = f"https://finnhub.io/api/v1/company-news"
            params = {
                'symbol': 'NVDA',
                'from': start_date,
                'to': end_date,
                'token': api_key
            }
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    logger.info(f"Finnhub News: {len(data)} articles for NVDA")
                    self.results['finnhub_news'] = {'status': 'success', 'count': len(data)}
                else:
                    self.results['finnhub_news'] = {'status': 'failed', 'code': response.status}
                    
        except Exception as e:
            logger.error(f"Finnhub test failed: {e}")
            self.results['finnhub'] = {'status': 'error', 'message': str(e)}
    
    async def test_perplexity_api(self, session):
        """Test Perplexity API - Exact example from .env.backup"""
        try:
            api_key = os.getenv("PERPLEXITY_API_KEY")
            
            url = "https://api.perplexity.ai/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": "sonar-pro",
                "messages": [
                    {"role": "system", "content": "You are a professional financial analyst."},
                    {"role": "user", "content": "Provide Apple Inc. (AAPL) latest stock price, market cap, P/E ratio, and analyst rating in structured JSON format."}
                ]
            }
            
            async with session.post(url, headers=headers, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    # Extract JSON from the response content
                    content = data['choices'][0]['message']['content']
                    logger.info(f"Perplexity: Got structured response with {len(content)} chars")
                    self.results['perplexity'] = {'status': 'success', 'response_length': len(content)}
                else:
                    self.results['perplexity'] = {'status': 'failed', 'code': response.status}
                    
        except Exception as e:
            logger.error(f"Perplexity test failed: {e}")
            self.results['perplexity'] = {'status': 'error', 'message': str(e)}
    
    async def test_polygon_api(self, session):
        """Test Polygon API - Based on .env.backup examples"""
        try:
            api_key = os.getenv("POLYGON_API_KEY")
            
            # Test news endpoint
            url = "https://api.polygon.io/v2/reference/news"
            params = {
                'ticker': 'AAPL',
                'apikey': api_key
            }
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    news_count = len(data.get('results', []))
                    logger.info(f"Polygon News: {news_count} articles")
                    self.results['polygon_news'] = {'status': 'success', 'count': news_count}
                else:
                    self.results['polygon_news'] = {'status': 'failed', 'code': response.status}
                    
        except Exception as e:
            logger.error(f"Polygon test failed: {e}")
            self.results['polygon'] = {'status': 'error', 'message': str(e)}
    
    async def test_alpaca_api(self, session):
        """Test Alpaca API - Based on .env.backup examples"""
        try:
            api_key = os.getenv("ALPACA_API_KEY")
            secret_key = os.getenv("ALPACA_SECRET_KEY")
            
            url = "https://data.alpaca.markets/v2/stocks/quotes/latest"
            headers = {
                "APCA-API-KEY-ID": api_key,
                "APCA-API-SECRET-KEY": secret_key
            }
            params = {
                'symbols': 'AAPL'
            }
            
            async with session.get(url, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    quotes = data.get('quotes', {})
                    logger.info(f"Alpaca Quotes: {len(quotes)} symbols")
                    self.results['alpaca_quotes'] = {'status': 'success', 'count': len(quotes)}
                else:
                    self.results['alpaca_quotes'] = {'status': 'failed', 'code': response.status}
                    
        except Exception as e:
            logger.error(f"Alpaca test failed: {e}")
            self.results['alpaca'] = {'status': 'error', 'message': str(e)}
    
    async def test_yahoo_api(self, session):
        """Test Yahoo Finance API - Based on .env.backup examples"""
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
            }
            
            # Test quote endpoint
            url = "https://query1.finance.yahoo.com/v7/finance/quote"
            params = {
                'symbols': 'AAPL,MSFT,GOOG'
            }
            
            async with session.get(url, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    quotes = data.get('quoteResponse', {}).get('result', [])
                    logger.info(f"Yahoo Quotes: {len(quotes)} symbols")
                    self.results['yahoo_quotes'] = {'status': 'success', 'count': len(quotes)}
                else:
                    self.results['yahoo_quotes'] = {'status': 'failed', 'code': response.status}
                    
        except Exception as e:
            logger.error(f"Yahoo test failed: {e}")
            self.results['yahoo'] = {'status': 'error', 'message': str(e)}
    
    async def test_reddit_api(self, session):
        """Test Reddit API - Based on .env.backup examples"""
        try:
            headers = {
                "User-Agent": "finance-rag-agent by u/sandeep"
            }
            
            url = "https://www.reddit.com/search.json"
            params = {
                'q': 'Apple stock',
                'sort': 'new',
                'limit': 25
            }
            
            async with session.get(url, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    posts = data.get('data', {}).get('children', [])
                    logger.info(f"Reddit Posts: {len(posts)} posts about Apple stock")
                    self.results['reddit_search'] = {'status': 'success', 'count': len(posts)}
                else:
                    self.results['reddit_search'] = {'status': 'failed', 'code': response.status}
                    
        except Exception as e:
            logger.error(f"Reddit test failed: {e}")
            self.results['reddit'] = {'status': 'error', 'message': str(e)}
    
    async def test_google_news_rss(self, session):
        """Test Google News RSS - Based on .env.backup examples"""
        try:
            url = "https://news.google.com/rss/search"
            params = {
                'q': 'Apple stock',
                'hl': 'en-IN',
                'gl': 'IN',
                'ceid': 'IN:en'
            }
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    content = await response.text()
                    # Count <item> tags in RSS
                    item_count = content.count('<item>')
                    logger.info(f"Google RSS: {item_count} news items")
                    self.results['google_rss'] = {'status': 'success', 'count': item_count}
                else:
                    self.results['google_rss'] = {'status': 'failed', 'code': response.status}
                    
        except Exception as e:
            logger.error(f"Google RSS test failed: {e}")
            self.results['google_rss'] = {'status': 'error', 'message': str(e)}
    
    async def run_all_tests(self):
        """Run all API tests"""
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
            await asyncio.gather(
                self.test_tiingo_api(session),
                self.test_finnhub_api(session),
                self.test_perplexity_api(session),
                self.test_polygon_api(session),
                self.test_alpaca_api(session),
                self.test_yahoo_api(session),
                self.test_reddit_api(session),
                self.test_google_news_rss(session),
                return_exceptions=True
            )
        
        return self.results
    
    def print_results(self):
        """Print test results"""
        print("\n" + "="*60)
        print("🧪 API PROVIDER TEST RESULTS")
        print("="*60)
        
        for provider, result in self.results.items():
            status = result.get('status', 'unknown')
            if status == 'success':
                extra_info = ""
                if 'count' in result:
                    extra_info = f" ({result['count']} items)"
                elif 'price' in result:
                    extra_info = f" (${result['price']})"
                print(f"✅ {provider:<20} SUCCESS{extra_info}")
            elif status == 'failed':
                print(f"❌ {provider:<20} FAILED (HTTP {result.get('code', '?')})")
            else:
                print(f"⚠️  {provider:<20} ERROR: {result.get('message', 'Unknown error')}")
        
        # Calculate success rate
        total_tests = len(self.results)
        successful_tests = sum(1 for r in self.results.values() if r.get('status') == 'success')
        success_rate = (successful_tests / total_tests) * 100 if total_tests > 0 else 0
        
        print(f"\n📊 Overall Success Rate: {success_rate:.1f}% ({successful_tests}/{total_tests})")
        
        if success_rate >= 80:
            print("🟢 Status: EXCELLENT - Ready for production")
        elif success_rate >= 60:
            print("🟡 Status: GOOD - Minor issues to address")
        else:
            print("🔴 Status: NEEDS ATTENTION - Multiple API failures")
        
        print("="*60)

async def main():
    """Main test runner"""
    print("🚀 Starting API Provider Tests...")
    print("Using API keys and endpoints from .env.backup examples")
    
    tester = APITester()
    await tester.run_all_tests()
    tester.print_results()
    
    print("\n💡 Next Steps:")
    print("1. Fix any failed APIs")
    print("2. Implement these working APIs in agent providers")
    print("3. Add proper fallback logic based on success rates")

if __name__ == "__main__":
    asyncio.run(main())
