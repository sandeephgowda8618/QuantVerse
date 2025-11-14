-- Fix missing database schema for uRISK system
-- This adds the missing tables and columns that the agents expect

-- 1. Create anomalies table with all required columns
CREATE TABLE IF NOT EXISTS anomalies (
    id SERIAL PRIMARY KEY,
    ticker VARCHAR(10) NOT NULL,
    anomaly_type VARCHAR(50) NOT NULL,
    severity VARCHAR(20) NOT NULL DEFAULT 'medium',
    description TEXT,
    detected_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    confidence_score FLOAT NOT NULL DEFAULT 0.5 CHECK (confidence_score >= 0 AND confidence_score <= 1),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for anomalies table
CREATE INDEX IF NOT EXISTS idx_anomalies_ticker_date ON anomalies (ticker, detected_at);
CREATE INDEX IF NOT EXISTS idx_anomalies_type ON anomalies (anomaly_type);
CREATE INDEX IF NOT EXISTS idx_anomalies_severity ON anomalies (severity);

-- 2. Add missing columns to existing market_prices table (if it exists)
-- Check if the table exists first
DO $$ 
BEGIN
    -- Add price column if it doesn't exist
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'market_prices' AND column_name = 'price') THEN
        ALTER TABLE market_prices ADD COLUMN price FLOAT;
    END IF;
    
    -- Add volume column if it doesn't exist  
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'market_prices' AND column_name = 'volume') THEN
        ALTER TABLE market_prices ADD COLUMN volume BIGINT;
    END IF;
    
    -- Add price_change_pct column if it doesn't exist
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'market_prices' AND column_name = 'price_change_pct') THEN
        ALTER TABLE market_prices ADD COLUMN price_change_pct FLOAT;
    END IF;
    
    -- Add timestamp column if it doesn't exist
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'market_prices' AND column_name = 'timestamp') THEN
        ALTER TABLE market_prices ADD COLUMN timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW();
    END IF;
EXCEPTION 
    WHEN undefined_table THEN
        -- If market_prices doesn't exist, create it
        CREATE TABLE market_prices (
            id SERIAL PRIMARY KEY,
            ticker VARCHAR(10) NOT NULL,
            price FLOAT NOT NULL,
            volume BIGINT,
            price_change_pct FLOAT,
            timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
            open_price FLOAT,
            high_price FLOAT,
            low_price FLOAT,
            close_price FLOAT
        );
        
        -- Create indexes for market_prices table
        CREATE INDEX IF NOT EXISTS idx_market_prices_ticker_timestamp ON market_prices (ticker, timestamp);
        CREATE INDEX IF NOT EXISTS idx_market_prices_timestamp ON market_prices (timestamp);
END $$;

-- 3. Create macro_events table for gap forecasting
CREATE TABLE IF NOT EXISTS macro_events (
    id SERIAL PRIMARY KEY,
    event_date TIMESTAMP WITH TIME ZONE NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    description TEXT NOT NULL,
    expected_impact VARCHAR(20) DEFAULT 'medium',
    asset_relevance TEXT[],
    announcement_time TIMESTAMP WITH TIME ZONE,
    previous_value FLOAT,
    forecast_value FLOAT,
    actual_value FLOAT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for macro_events table
CREATE INDEX IF NOT EXISTS idx_macro_events_date_type ON macro_events (event_date, event_type);
CREATE INDEX IF NOT EXISTS idx_macro_events_type ON macro_events (event_type);

-- 4. Create historical_gaps table for gap analysis
CREATE TABLE IF NOT EXISTS historical_gaps (
    id SERIAL PRIMARY KEY,
    ticker VARCHAR(10) NOT NULL,
    gap_date TIMESTAMP WITH TIME ZONE NOT NULL,
    open_price FLOAT NOT NULL,
    prev_close FLOAT NOT NULL,
    gap_size_pct FLOAT NOT NULL,
    gap_direction VARCHAR(10) NOT NULL CHECK (gap_direction IN ('up', 'down')),
    volume_ratio FLOAT DEFAULT 1.0,
    catalyst_identified BOOLEAN DEFAULT false,
    event_correlation VARCHAR(100),
    market_session VARCHAR(20) DEFAULT 'regular',
    gap_magnitude FLOAT
);

-- Create indexes for historical_gaps table
CREATE INDEX IF NOT EXISTS idx_historical_gaps_ticker_date ON historical_gaps (ticker, gap_date);
CREATE INDEX IF NOT EXISTS idx_historical_gaps_magnitude ON historical_gaps (gap_magnitude);
CREATE INDEX IF NOT EXISTS idx_historical_gaps_direction ON historical_gaps (gap_direction);

-- 5. Create regulatory_announcements table
CREATE TABLE IF NOT EXISTS regulatory_announcements (
    id SERIAL PRIMARY KEY,
    announcement_date TIMESTAMP WITH TIME ZONE NOT NULL,
    agency VARCHAR(50) NOT NULL,
    sector_affected VARCHAR(100)[],
    announcement_type VARCHAR(50) NOT NULL,
    description TEXT NOT NULL,
    expected_impact VARCHAR(20) DEFAULT 'medium',
    implementation_date TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for regulatory_announcements table
CREATE INDEX IF NOT EXISTS idx_regulatory_announcements_date ON regulatory_announcements (announcement_date);
CREATE INDEX IF NOT EXISTS idx_regulatory_announcements_agency ON regulatory_announcements (agency);

-- 6. Insert some sample data for testing
INSERT INTO anomalies (ticker, anomaly_type, severity, description, confidence_score) VALUES
('NVDA', 'volume_spike', 'high', 'Unusual volume detected: 300% above average', 0.85),
('AAPL', 'price_movement', 'medium', 'Significant price movement detected', 0.72),
('TSLA', 'options_flow', 'high', 'Unusual options activity detected', 0.91)
ON CONFLICT DO NOTHING;

INSERT INTO macro_events (event_date, event_type, description, expected_impact) VALUES
('2025-11-20 14:00:00+00', 'fomc', 'FOMC Meeting Minutes Release', 'high'),
('2025-11-22 13:30:00+00', 'economic_data', 'GDP Report Q3 2025', 'medium'),
('2025-11-25 08:30:00+00', 'economic_data', 'Consumer Confidence Index', 'low')
ON CONFLICT DO NOTHING;

INSERT INTO historical_gaps (ticker, gap_date, open_price, prev_close, gap_size_pct, gap_direction) VALUES
('NVDA', '2025-11-10 09:30:00+00', 152.50, 148.75, 2.52, 'up'),
('AAPL', '2025-11-08 09:30:00+00', 224.80, 227.55, -1.21, 'down'),
('TSLA', '2025-11-05 09:30:00+00', 248.90, 245.20, 1.51, 'up')
ON CONFLICT DO NOTHING;

-- 7. Create helper function to safely add sample market data
CREATE OR REPLACE FUNCTION add_sample_market_data() RETURNS void AS $$
BEGIN
    -- Add sample market data only if table exists and has the right columns
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'market_prices') THEN
        INSERT INTO market_prices (ticker, price, volume, price_change_pct, timestamp, source) VALUES
        ('NVDA', 148.75, 45000000, 2.15, '2025-11-13 16:00:00+00', 'manual'),
        ('AAPL', 227.55, 52000000, -0.85, '2025-11-13 16:00:00+00', 'manual'),
        ('TSLA', 245.20, 38000000, 1.25, '2025-11-13 16:00:00+00', 'manual')
        ON CONFLICT ON CONSTRAINT market_prices_ticker_timestamp_source_key DO NOTHING;
    END IF;
END;
$$ LANGUAGE plpgsql;

-- Execute the helper function
SELECT add_sample_market_data();

-- 8. Create view for easy access to recent market data
CREATE OR REPLACE VIEW recent_market_data AS
SELECT 
    ticker,
    price as current_price,
    volume,
    price_change_pct,
    timestamp,
    EXTRACT(EPOCH FROM (NOW() - timestamp))/3600 as hours_ago
FROM market_prices 
WHERE timestamp >= NOW() - INTERVAL '24 hours'
ORDER BY ticker, timestamp DESC;

COMMENT ON TABLE anomalies IS 'Stores detected market anomalies with confidence scores';
COMMENT ON TABLE macro_events IS 'Upcoming macro economic events for gap forecasting';
COMMENT ON TABLE historical_gaps IS 'Historical gap data for pattern analysis';
COMMENT ON TABLE regulatory_announcements IS 'Regulatory announcements affecting markets';
COMMENT ON VIEW recent_market_data IS 'Recent market data within 24 hours';

-- Grant permissions (adjust as needed)
-- GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO urisk_user;
-- GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO urisk_user;
