-- Migration: Add missing tables for RAG system
-- Addresses schema mismatches found in testing

-- Add anomalies table for tracking unusual market events
CREATE TABLE IF NOT EXISTS anomalies (
    id BIGSERIAL PRIMARY KEY,
    ticker VARCHAR(32) REFERENCES assets(ticker) ON DELETE CASCADE,
    anomaly_type VARCHAR(50) NOT NULL,
    severity VARCHAR(20) CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    description TEXT,
    detected_at TIMESTAMP WITH TIME ZONE NOT NULL,
    confidence_score NUMERIC(3,2) CHECK (confidence_score >= 0 AND confidence_score <= 1),
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Add price column to market_prices for compatibility
ALTER TABLE market_prices 
ADD COLUMN IF NOT EXISTS price NUMERIC(12,4) 
GENERATED ALWAYS AS (close) STORED;

-- Add price_change_pct column
ALTER TABLE market_prices 
ADD COLUMN IF NOT EXISTS price_change_pct NUMERIC(8,4);

-- Create indices for performance
CREATE INDEX IF NOT EXISTS idx_anomalies_ticker_detected ON anomalies(ticker, detected_at DESC);
CREATE INDEX IF NOT EXISTS idx_anomalies_type ON anomalies(anomaly_type);
CREATE INDEX IF NOT EXISTS idx_market_prices_ticker_timestamp ON market_prices(ticker, timestamp DESC);

-- Insert sample anomaly data for testing
INSERT INTO anomalies (ticker, anomaly_type, severity, description, detected_at, confidence_score)
VALUES 
    ('NVDA', 'volume_spike', 'HIGH', 'Unusual volume spike detected during trading session', NOW() - INTERVAL '2 hours', 0.87),
    ('NVDA', 'option_flow', 'MEDIUM', 'Large call option purchases detected', NOW() - INTERVAL '4 hours', 0.72),
    ('AAPL', 'price_gap', 'MEDIUM', 'Overnight gap exceeding normal range', NOW() - INTERVAL '1 day', 0.65),
    ('TSLA', 'sentiment_shift', 'HIGH', 'Rapid sentiment change in social media', NOW() - INTERVAL '6 hours', 0.81),
    ('MSFT', 'earnings_surprise', 'MEDIUM', 'Earnings beat expectations significantly', NOW() - INTERVAL '3 days', 0.75),
    ('SPY', 'macro_correlation', 'LOW', 'Decoupling from typical macro correlations', NOW() - INTERVAL '1 hour', 0.45)
ON CONFLICT DO NOTHING;

-- Insert sample market price data with calculated columns
INSERT INTO market_prices (ticker, timestamp, open, high, low, close, volume, source, price_change_pct)
VALUES 
    ('NVDA', NOW() - INTERVAL '1 hour', 125.50, 127.80, 124.90, 126.75, 1250000, 'alpha_vantage', 1.02),
    ('AAPL', NOW() - INTERVAL '1 hour', 185.20, 186.50, 184.80, 185.90, 850000, 'alpha_vantage', 0.38),
    ('TSLA', NOW() - INTERVAL '1 hour', 210.30, 212.40, 208.90, 209.80, 2100000, 'alpha_vantage', -0.24),
    ('MSFT', NOW() - INTERVAL '1 hour', 378.90, 381.20, 377.50, 380.10, 950000, 'alpha_vantage', 0.32),
    ('SPY', NOW() - INTERVAL '1 hour', 445.20, 446.80, 444.50, 446.30, 5200000, 'alpha_vantage', 0.25)
ON CONFLICT (ticker, timestamp, source) DO NOTHING;

-- Ensure assets exist
INSERT INTO assets (ticker, asset_name, exchange, asset_type, sector) 
VALUES 
    ('NVDA', 'NVIDIA Corporation', 'NASDAQ', 'STOCK', 'Technology'),
    ('AAPL', 'Apple Inc.', 'NASDAQ', 'STOCK', 'Technology'),
    ('TSLA', 'Tesla Inc.', 'NASDAQ', 'STOCK', 'Consumer Cyclical'),
    ('MSFT', 'Microsoft Corporation', 'NASDAQ', 'STOCK', 'Technology'),
    ('SPY', 'SPDR S&P 500 ETF Trust', 'NYSE ARCA', 'ETF', 'Diversified')
ON CONFLICT (ticker) DO NOTHING;
