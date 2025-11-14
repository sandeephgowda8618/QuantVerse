"""
Social Media Aggregator - Real-time sentiment from Reddit and other platforms
Supports: Reddit search API, future Twitter/X integration
"""

import logging
import asyncio
import aiohttp
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
import re
import time

from .interfaces import SocialPost
from ..config.settings import Settings

logger = logging.getLogger(__name__)

class SocialAggregator:
    """
    Social media sentiment aggregation with Reddit focus
    """
    
    def __init__(self):
        self.settings = Settings()
        
    async def get_posts(self, symbol: str, start: datetime, end: datetime) -> List[SocialPost]:
        """
        Fetch social media posts about a symbol
        """
        posts = []
        
        try:
            async with aiohttp.ClientSession() as session:
                # Gather from available sources
                tasks = [
                    self._fetch_reddit_posts(session, symbol, start, end),
                ]
                
                # Add Twitter/X if API keys available
                if hasattr(self.settings, 'TWITTER_API_KEY') and self.settings.TWITTER_API_KEY:
                    tasks.append(self._fetch_twitter_posts(session, symbol, start, end))
                
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Combine results
                for result in results:
                    if isinstance(result, list):
                        posts.extend(result)
                    elif isinstance(result, Exception):
                        logger.warning(f"Social source failed: {result}")
                
                # Filter by timeframe and add sentiment
                posts = [p for p in posts if start <= p.ts <= end]
                posts = await self._add_sentiment_analysis(posts)
                
                logger.info(f"Aggregated {len(posts)} social posts for {symbol}")
                return posts
                
        except Exception as e:
            logger.error(f"Social aggregation failed for {symbol}: {e}")
            return []
    
    async def _fetch_reddit_posts(self, session: aiohttp.ClientSession, 
                                 symbol: str, start: datetime, end: datetime) -> List[SocialPost]:
        """
        Fetch Reddit posts using public search API
        """
        try:
            # Search multiple subreddits
            subreddits = ['stocks', 'investing', 'SecurityAnalysis', 'StockMarket', 'wallstreetbets']
            posts = []
            
            for subreddit in subreddits:
                try:
                    # Reddit public search endpoint
                    params = {
                        'q': f'{symbol} OR ${symbol}',
                        'restrict_sr': 1,
                        'sr': subreddit,
                        'sort': 'new',
                        'limit': 25,
                        't': 'day'  # Last day
                    }
                    
                    url = f"https://www.reddit.com/r/{subreddit}/search.json"
                    headers = {
                        'User-Agent': self.settings.REDDIT_USER_AGENT or 'urisk-app/1.0'
                    }
                    
                    async with session.get(url, params=params, headers=headers) as response:
                        if response.status == 200:
                            data = await response.json()
                            
                            for item in data.get('data', {}).get('children', []):
                                post_data = item.get('data', {})
                                
                                try:
                                    # Convert Reddit timestamp to datetime
                                    created_utc = datetime.fromtimestamp(
                                        post_data.get('created_utc', time.time()),
                                        tz=timezone.utc
                                    )
                                    
                                    # Combine title and text
                                    text = post_data.get('title', '')
                                    if post_data.get('selftext'):
                                        text += ' ' + post_data.get('selftext', '')
                                    
                                    posts.append(SocialPost(
                                        id=f"reddit_{post_data.get('id')}",
                                        symbol=symbol,
                                        ts=created_utc,
                                        text=text[:500],  # Limit text length
                                        score=post_data.get('score', 0),
                                        platform='reddit',
                                        url=f"https://reddit.com{post_data.get('permalink', '')}"
                                    ))
                                    
                                except (KeyError, ValueError) as e:
                                    logger.warning(f"Skipped malformed Reddit post: {e}")
                                    continue
                        
                        # Rate limiting - Reddit is strict
                        await asyncio.sleep(0.5)
                        
                except Exception as e:
                    logger.warning(f"Reddit subreddit {subreddit} failed: {e}")
                    continue
            
            return posts
            
        except Exception as e:
            logger.error(f"Reddit posts fetch failed: {e}")
            return []
    
    async def _fetch_twitter_posts(self, session: aiohttp.ClientSession,
                                  symbol: str, start: datetime, end: datetime) -> List[SocialPost]:
        """
        Fetch Twitter/X posts (requires API access)
        """
        # Placeholder for Twitter API integration
        # Would need Twitter API v2 with bearer token
        logger.info("Twitter integration not yet implemented")
        return []
    
    async def _add_sentiment_analysis(self, posts: List[SocialPost]) -> List[SocialPost]:
        """
        Add sentiment analysis to posts
        """
        for post in posts:
            if post.sentiment is None:
                # Analyze post text
                sentiment = self._analyze_post_sentiment(post.text)
                post.sentiment = sentiment
        
        return posts
    
    def _analyze_post_sentiment(self, text: str) -> float:
        """
        Analyze sentiment of social media post
        Returns float between -1 (negative) and +1 (positive)
        """
        # Financial social media specific keywords
        positive_keywords = [
            'bullish', 'bull', 'moon', 'rocket', 'buy', 'calls', 'long', 'hodl',
            'diamond hands', 'to the moon', 'gains', 'pump', 'rally', 'breakout',
            'strong', 'beat earnings', 'upgrade', 'buy rating'
        ]
        
        negative_keywords = [
            'bearish', 'bear', 'puts', 'short', 'sell', 'dump', 'crash', 
            'paper hands', 'loss', 'losses', 'red', 'drill', 'plummet',
            'weak', 'miss earnings', 'downgrade', 'sell rating', 'bagholding'
        ]
        
        # Emoji sentiment (common in social media)
        positive_emojis = ['🚀', '🌙', '💎', '🦍', '🔥', '📈', '💚', '🟢']
        negative_emojis = ['📉', '💀', '🔻', '🩸', '😭', '💔', '🔴', '⬇️']
        
        text_lower = text.lower()
        
        # Count keyword matches
        positive_count = sum(1 for kw in positive_keywords if kw in text_lower)
        negative_count = sum(1 for kw in negative_keywords if kw in text_lower)
        
        # Count emoji matches
        positive_count += sum(1 for emoji in positive_emojis if emoji in text)
        negative_count += sum(1 for emoji in negative_emojis if emoji in text)
        
        # Calculate sentiment score
        total_count = positive_count + negative_count
        if total_count == 0:
            return 0.0
            
        sentiment = (positive_count - negative_count) / total_count
        return max(-1.0, min(1.0, sentiment))
    
    async def get_sentiment_metrics(self, posts: List[SocialPost]) -> Dict[str, Any]:
        """
        Calculate aggregate sentiment metrics
        """
        if not posts:
            return {
                'average_sentiment': 0.0,
                'sentiment_distribution': {'positive': 0, 'neutral': 0, 'negative': 0},
                'total_posts': 0,
                'total_engagement': 0
            }
        
        sentiments = [p.sentiment or 0.0 for p in posts]
        scores = [p.score for p in posts]
        
        # Categorize sentiment
        positive = len([s for s in sentiments if s > 0.1])
        negative = len([s for s in sentiments if s < -0.1])
        neutral = len(posts) - positive - negative
        
        return {
            'average_sentiment': sum(sentiments) / len(sentiments),
            'sentiment_distribution': {
                'positive': positive,
                'neutral': neutral, 
                'negative': negative
            },
            'total_posts': len(posts),
            'total_engagement': sum(scores),
            'volume_spike_factor': self._calculate_volume_spike(posts)
        }
    
    def _calculate_volume_spike(self, posts: List[SocialPost]) -> float:
        """
        Calculate if social volume is spiking compared to normal
        """
        # Simple approach: compare recent posts to baseline
        # In production, would compare to historical averages
        if len(posts) < 10:
            return 1.0
        
        # Assume baseline is 10 posts per time window
        baseline = 10
        spike_factor = len(posts) / baseline
        
        return min(spike_factor, 10.0)  # Cap at 10x
