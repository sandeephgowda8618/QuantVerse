"""
Social Media Agent - Real-time social sentiment analysis 
Fetches Reddit posts, Twitter mentions, and analyzes sentiment spikes
"""

import logging
import asyncio
import aiohttp
import json
import re
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from ..langgraph.schema import AgentOutput
from ..data_providers.interfaces import SocialPost
from ..config.settings import Settings

logger = logging.getLogger(__name__)

class SocialMediaAgent:
    """
    Social Media Agent - Fetches and analyzes social sentiment data
    """
    
    def __init__(self):
        self.settings = Settings()
        self.session = None
        
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Main execution method for social media analysis
        """
        try:
            logger.info(f"SocialAgent analyzing {symbol} for query: {query}")
            
            # Set default time window
            if not end_time:
                end_time = datetime.now(timezone.utc)
            if not start_time:
                start_time = end_time - timedelta(hours=6)  # Default: last 6 hours
            
            # Fetch social media data
            social_data = await self._fetch_social_data(symbol, start_time, end_time)
            
            # Analyze sentiment and volume
            analysis = await self._analyze_social_sentiment(social_data, query)
            
            # Build response
            return AgentOutput(
                agent_name="social",
                confidence=analysis["confidence"],
                key_finding=analysis["summary"],
                time_window={
                    "start": start_time.isoformat(),
                    "end": end_time.isoformat()
                },
                metrics=analysis["metrics"],
                evidence=analysis["evidence"]
            )
            
        except Exception as e:
            logger.error(f"SocialAgent failed for {symbol}: {e}")
            return AgentOutput(
                agent_name="social",
                confidence=0.1,
                key_finding=f"Social media analysis failed: {str(e)}",
                metrics=[],
                evidence=[]
            )
    
    async def _fetch_social_data(self, symbol: str, start_time: datetime, 
                                end_time: datetime) -> Dict[str, Any]:
        """
        Fetch social media data from Reddit and other sources
        """
        social_data = {
            "reddit_posts": [],
            "twitter_posts": [],
            "total_volume": 0,
            "sentiment_scores": []
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                self.session = session
                
                # Fetch Reddit data
                reddit_posts = await self._fetch_reddit_posts(symbol, start_time, end_time)
                social_data["reddit_posts"] = reddit_posts
                
                # TODO: Add Twitter API when available
                # twitter_posts = await self._fetch_twitter_posts(symbol, start_time, end_time)
                # social_data["twitter_posts"] = twitter_posts
                
                # Calculate total volume and sentiment
                all_posts = reddit_posts  # + twitter_posts when available
                social_data["total_volume"] = len(all_posts)
                social_data["sentiment_scores"] = [post.get("sentiment", 0) for post in all_posts if post.get("sentiment")]
                
        except Exception as e:
            logger.error(f"Error fetching social data for {symbol}: {e}")
        
        return social_data
    
    async def _fetch_reddit_posts(self, symbol: str, start_time: datetime, 
                                 end_time: datetime) -> List[Dict[str, Any]]:
        """
        Fetch Reddit posts using public search endpoint
        """
        posts = []
        
        try:
            # Search terms for the symbol
            search_terms = [
                f"{symbol} stock",
                f"${symbol}",
                symbol.lower()
            ]
            
            for term in search_terms:
                url = f"https://www.reddit.com/search.json"
                params = {
                    "q": term,
                    "sort": "new",
                    "limit": 25,
                    "t": "day"  # last 24 hours
                }
                
                try:
                    if not self.session:
                        continue
                    async with self.session.get(url, params=params) as response:
                        if response.status == 200:
                            data = await response.json()
                            
                            for post_data in data.get("data", {}).get("children", []):
                                post = post_data.get("data", {})
                                
                                # Filter by time window
                                post_time = datetime.fromtimestamp(post.get("created_utc", 0), timezone.utc)
                                if start_time <= post_time <= end_time:
                                    
                                    # Extract and analyze text
                                    text = post.get("title", "") + " " + post.get("selftext", "")
                                    sentiment = self._analyze_text_sentiment(text)
                                    
                                    posts.append({
                                        "id": post.get("id"),
                                        "symbol": symbol,
                                        "timestamp": post_time.isoformat(),
                                        "title": post.get("title", ""),
                                        "text": text[:500],  # Truncate long texts
                                        "score": post.get("score", 0),
                                        "num_comments": post.get("num_comments", 0),
                                        "subreddit": post.get("subreddit", ""),
                                        "url": f"https://reddit.com{post.get('permalink', '')}",
                                        "platform": "reddit",
                                        "sentiment": sentiment,
                                        "engagement": post.get("score", 0) + post.get("num_comments", 0)
                                    })
                        
                except Exception as e:
                    logger.warning(f"Reddit search failed for term {term}: {e}")
                    continue
                    
                # Small delay to avoid rate limiting
                await asyncio.sleep(0.2)
                
        except Exception as e:
            logger.error(f"Reddit fetch failed for {symbol}: {e}")
        
        logger.info(f"Fetched {len(posts)} Reddit posts for {symbol}")
        return posts
    
    def _analyze_text_sentiment(self, text: str) -> float:
        """
        Simple sentiment analysis using keyword scoring
        Returns: -1.0 (very negative) to +1.0 (very positive)
        """
        if not text:
            return 0.0
        
        text_lower = text.lower()
        
        # Positive keywords
        positive_words = [
            "bullish", "buy", "long", "call", "moon", "rocket", "gains", "profit",
            "strong", "good", "great", "excellent", "positive", "up", "rise",
            "breakout", "rally", "surge", "pumping", "green", "winner"
        ]
        
        # Negative keywords  
        negative_words = [
            "bearish", "sell", "short", "put", "crash", "dump", "loss", "red",
            "weak", "bad", "terrible", "negative", "down", "fall", "drop",
            "breakdown", "decline", "plunge", "dumping", "bagholding"
        ]
        
        # Neutral/uncertainty keywords (reduce confidence)
        uncertainty_words = [
            "maybe", "possibly", "might", "could", "uncertain", "unclear",
            "confused", "sideways", "flat", "consolidation"
        ]
        
        # Count occurrences
        positive_count = sum(1 for word in positive_words if word in text_lower)
        negative_count = sum(1 for word in negative_words if word in text_lower)
        uncertainty_count = sum(1 for word in uncertainty_words if word in text_lower)
        
        # Calculate sentiment score
        total_sentiment_words = positive_count + negative_count + uncertainty_count
        
        if total_sentiment_words == 0:
            return 0.0  # Neutral if no sentiment words found
        
        # Basic scoring
        sentiment = (positive_count - negative_count) / max(total_sentiment_words, 1)
        
        # Reduce confidence for uncertainty
        if uncertainty_count > 0:
            sentiment *= (1 - uncertainty_count / (total_sentiment_words * 2))
        
        # Clamp to [-1, 1]
        return max(-1.0, min(1.0, sentiment))
    
    async def _analyze_social_sentiment(self, social_data: Dict[str, Any], 
                                       query: str) -> Dict[str, Any]:
        """
        Analyze social sentiment data and generate insights
        """
        reddit_posts = social_data.get("reddit_posts", [])
        total_volume = social_data.get("total_volume", 0)
        sentiment_scores = social_data.get("sentiment_scores", [])
        
        # Calculate metrics
        avg_sentiment = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 0
        positive_ratio = len([s for s in sentiment_scores if s > 0]) / max(len(sentiment_scores), 1)
        negative_ratio = len([s for s in sentiment_scores if s < 0]) / max(len(sentiment_scores), 1)
        
        # Volume analysis (compare to typical levels)
        # Simple heuristic: >20 posts in 6 hours = high activity
        volume_spike_factor = total_volume / 10.0  # Baseline of 10 posts
        
        # Generate key findings
        if avg_sentiment < -0.3:
            sentiment_desc = "strongly negative"
            confidence = 0.8 if total_volume > 15 else 0.6
        elif avg_sentiment < -0.1:
            sentiment_desc = "moderately negative" 
            confidence = 0.7 if total_volume > 10 else 0.5
        elif avg_sentiment > 0.3:
            sentiment_desc = "strongly positive"
            confidence = 0.8 if total_volume > 15 else 0.6
        elif avg_sentiment > 0.1:
            sentiment_desc = "moderately positive"
            confidence = 0.7 if total_volume > 10 else 0.5
        else:
            sentiment_desc = "neutral"
            confidence = 0.4 if total_volume > 5 else 0.2
        
        # Adjust confidence based on volume
        if total_volume < 3:
            confidence *= 0.5  # Low confidence for very low volume
        elif volume_spike_factor > 3:
            confidence = min(0.9, confidence + 0.1)  # Higher confidence for volume spikes
        
        # Build summary
        if volume_spike_factor > 2:
            summary = f"{volume_spike_factor:.1f}x spike in social volume with {sentiment_desc} sentiment"
        else:
            summary = f"Social sentiment is {sentiment_desc} with normal volume"
        
        # Extract top posts for evidence
        evidence = []
        top_posts = sorted(reddit_posts, key=lambda x: x.get("engagement", 0), reverse=True)[:3]
        
        for post in top_posts:
            evidence.append({
                "type": "social_post",
                "platform": post.get("platform", "reddit"),
                "timestamp": post.get("timestamp"),
                "engagement": post.get("engagement", 0),
                "sentiment": post.get("sentiment", 0),
                "sample_text": post.get("title", "")[:100],
                "url": post.get("url")
            })
        
        # Metrics for visualization
        metrics = [
            {
                "name": "average_sentiment",
                "value": round(avg_sentiment, 3),
                "unit": "score"
            },
            {
                "name": "total_posts",
                "value": total_volume,
                "unit": "count"
            },
            {
                "name": "positive_ratio",
                "value": round(positive_ratio, 3),
                "unit": "ratio"
            },
            {
                "name": "volume_spike_factor",
                "value": round(volume_spike_factor, 2),
                "unit": "x"
            },
            {
                "name": "sentiment_timeseries",
                "type": "timeseries",
                "points": [
                    {
                        "t": post.get("timestamp"),
                        "sentiment": post.get("sentiment", 0),
                        "volume": 1
                    }
                    for post in reddit_posts[-20:]  # Last 20 posts for timeline
                ]
            }
        ]
        
        return {
            "confidence": confidence,
            "summary": summary,
            "metrics": metrics,
            "evidence": evidence
        }
