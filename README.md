# Northern Lights Trading Engine

A sophisticated algorithmic trading engine implementing Order Block (OB) trading strategies with real-time market data ingestion, advanced market structure analysis, and trade simulation.

## 🚀 Features

- **Real-time Market Data Ingestion**
  - Binance API integration
  - TwelveData API support
  - CSV file data loading
  - Async data processing

- **Advanced Market Analysis**
  - Cumulative Volume Delta (CVD) analysis
  - Market structure detection (BOS/CHoCH)
  - Liquidity sweep identification
  - Order block detection and scoring
  - Imbalance analysis

- **Trading Capabilities**
  - Order management system
  - Trade simulation
  - Performance tracking
  - Risk management

- **Rich Dashboard**
  - Live terminal dashboard
  - Colored output with Rich library
  - Real-time analysis updates
  - Performance metrics

## 📦 Installation

### Prerequisites

- Python 3.9 or higher
- pip package manager

### Install from Source

```bash
# Clone the repository
git clone https://github.com/northernlights/trading-engine.git
cd trading-engine

# Install dependencies
pip install -r requirements.txt

# Install in development mode
pip install -e .
```

### Install Dependencies Only

```bash
pip install -r requirements.txt
```

## ⚙️ Configuration

### Configuration File

Create a configuration file `config/config.toml`:

```toml
[data]
source = "binance"          # Data source: csv, binance, or twelvedata
symbol = "BTCUSDT"         # Trading symbol
interval = "4h"            # Candle interval
limit = 100                # Number of candles to fetch

[binance]
endpoint = "https://api.binance.com/api/v3/klines"
api_key = ""               # Optional for public data
api_secret = ""

[twelvedata]
endpoint = "https://api.twelvedata.com/time_series"
apikey = "your_api_key"    # Required for TwelveData

[csv]
path = "data/historical_data.csv"

[analysis]
min_candle_count = 75
tail_analysis_candles = 100
swing_lookback = 5

[dashboard]
refresh_interval = 900     # 15 minutes
```

### Environment Variables

You can also configure using environment variables:

```bash
export TRADING_SOURCE=binance
export TRADING_SYMBOL=BTCUSDT
export TRADING_INTERVAL=4h
export BINANCE_API_KEY=your_api_key
export TWELVEDATA_APIKEY=your_api_key
```

## 🚀 Usage

### Command Line Interface

The trading engine provides a comprehensive CLI:

```bash
# Run single analysis
nl-trading run --config config/config.toml

# Run with CLI overrides
nl-trading run --symbol ETHUSDT --interval 1h --limit 200

# Run in daemon mode (continuous analysis)
nl-trading run --daemon --config config/config.toml

# Test data source connection
nl-trading test-connection --config config/config.toml

# Show configuration info
nl-trading config-info --config config/config.toml

# Create sample CSV data for testing
nl-trading create-sample-data sample_data.csv --count 500
```

### Python API

```python
import asyncio
from trading_engine import TradingConfig, DataReader, CVDAnalyzer

async def main():
    # Load configuration
    config = TradingConfig.load_from_toml("config/config.toml")
    
    # Read market data
    reader = DataReader(config)
    candles = await reader.read_data()
    
    # Perform CVD analysis
    cvd_analyzer = CVDAnalyzer()
    cvd_series = cvd_analyzer.compute_cvd(candles)
    
    print(f"Analyzed {len(candles)} candles")
    print(f"Latest CVD: {cvd_analyzer.latest_cvd()}")

# Run the analysis
asyncio.run(main())
```

## 📊 Analysis Components

### CVD Analyzer

Cumulative Volume Delta analysis for detecting buying/selling pressure:

```python
from trading_engine.analysis import CVDAnalyzer

analyzer = CVDAnalyzer()
cvd_series = analyzer.compute_cvd(candles)
divergence = analyzer.detect_cvd_divergence(candles)
trend = analyzer.analyze_cvd_trend(candles)
```

### Market Structure

Advanced market structure analysis:

```python
from trading_engine.analysis import MarketStructure, MarketStructureGraph

# Detect swing points and structure events
structure = MarketStructure()
structure.detect_swing_points(candles)

# Build structure graph
graph = MarketStructureGraph()
graph.build(structure.swing_points)
```

### Order Block Detection

Sophisticated order block identification:

```python
from trading_engine.analysis import OrderBlockAnalyzer

analyzer = OrderBlockAnalyzer(config)
await analyzer.analyze()  # Performs full analysis
```

## 🔧 Development

### Project Structure

```
trading_engine/
├── core/                  # Core data structures and config
│   ├── candle.py         # OHLCV candle model
│   ├── config.py         # Configuration management
│   └── exceptions.py     # Custom exceptions
├── data/                 # Data ingestion layer
│   ├── api_reader.py     # API data readers
│   ├── csv_reader.py     # CSV data reader
│   └── data_reader.py    # Main data reader
├── analysis/             # Analysis components
│   ├── cvd_analyzer.py   # CVD analysis
│   ├── market_structure.py # Market structure detection
│   └── order_block_analyzer.py # Order block analysis
├── trading/              # Trading components
│   ├── order.py          # Order management
│   └── order_book.py     # Order book simulation
├── utils/                # Utilities
│   ├── config.py         # Configuration utilities
│   └── logging_utils.py  # Logging setup
└── cli.py                # Command line interface
```

### Running Tests

```bash
# Install development dependencies
pip install -r requirements-dev.txt

# Run tests
pytest

# Run tests with coverage
pytest --cov=trading_engine

# Run specific test file
pytest tests/test_cvd_analyzer.py
```

### Code Quality

```bash
# Format code
black trading_engine/
isort trading_engine/

# Lint code
ruff trading_engine/
mypy trading_engine/
```

## 📈 Performance

The engine is optimized for performance:

- **Numba JIT compilation** for numerical computations
- **Async/await patterns** for I/O operations
- **Pandas/NumPy** for efficient data processing
- **Caching mechanisms** for repeated calculations

## 🔒 Security

- API keys are never logged or exposed
- Configuration supports environment variable overrides
- Secure HTTP connections (HTTPS only)
- Input validation and sanitization

## 📝 Logging

Comprehensive logging with structured output:

```python
# Setup logging
from trading_engine.utils import setup_logging

setup_logging(
    level="INFO",
    format_type="rich",  # or "json" for structured logs
    log_file="logs/trading.log"
)
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Original C++ implementation inspiration
- Binance and TwelveData for market data APIs
- Rich library for beautiful terminal output
- The Python trading community

## 📞 Support

- 📧 Email: dev@northernlights.trading
- 🐛 Issues: [GitHub Issues](https://github.com/northernlights/trading-engine/issues)
- 📖 Documentation: [docs.northernlights.trading](https://docs.northernlights.trading)

---

**Disclaimer**: This software is for educational and research purposes only. Trading involves substantial risk of loss and is not suitable for all investors. Past performance is not indicative of future results.
