# 🚀 Northern Lights Trading Engine - Setup Guide for Friends

## 📋 **WHAT YOUR FRIEND NEEDS TO DO**

### **Step 1: System Requirements**
- **Python 3.8+** (Python 3.9-3.11 recommended)
- **Windows, macOS, or Linux**
- **Internet connection** (for live data)
- **Web browser** (Chrome, Firefox, Edge, Safari)

### **Step 2: Get the Files**
Your friend needs these **essential files** from you:

**📁 Core Files (Required):**
```
📄 streamlit_dashboard.py          # Main dashboard interface
📄 order_block_analyzer.py         # Order Block detection engine
📄 dual_source_reader.py           # Smart data routing
📄 config/config.toml               # Configuration file
📄 requirements.txt                 # Python dependencies
📄 run_trading_engine.py           # Quick start script
```

**📁 Trading Engine Folder (Required):**
```
📂 trading_engine/
   ├── 📂 core/
   │   ├── config.py
   │   └── __init__.py
   ├── 📂 data/
   │   ├── data_reader.py
   │   ├── api_reader.py
   │   └── __init__.py
   ├── 📂 analysis/
   │   ├── cvd_analyzer.py
   │   └── __init__.py
   └── __init__.py
```

**📁 Optional Files (Helpful):**
```
📄 SETUP_GUIDE_FOR_FRIENDS.md      # This guide
📄 EXPANDED_TRADING_OPTIONS.md     # Feature overview
📄 INTERVAL_MAPPING_REFERENCE.md   # Technical reference
```

---

## 🛠️ **INSTALLATION STEPS**

### **Step 3: Install Python Dependencies**

**Option A: Using requirements.txt (Recommended)**
```bash
# Navigate to the project folder
cd Northern_Lights-NL-core-v1.0.0-beta

# Install all dependencies
pip install -r requirements.txt
```

**Option B: Manual Installation**
```bash
pip install streamlit pandas numpy asyncio aiohttp toml loguru
```

### **Step 4: Verify Installation**
```bash
# Test if Python can import the modules
python -c "import streamlit; import pandas; import asyncio; print('✅ All dependencies installed!')"
```

---

## ⚙️ **CONFIGURATION SETUP**

### **Step 5: Configure API Keys**

**Edit `config/config.toml`:**

**For TwelveData (Forex pairs):**
```toml
[twelvedata]
apikey = "YOUR_TWELVEDATA_API_KEY_HERE"
```

**Get FREE TwelveData API Key:**
1. Go to: https://twelvedata.com/
2. Sign up for free account
3. Get API key from dashboard
4. Replace `"YOUR_TWELVEDATA_API_KEY_HERE"` with actual key

**For Binance (Crypto pairs - Optional):**
```toml
[binance]
api_key = ""        # Leave empty for public data
api_secret = ""     # Leave empty for public data
```
*Note: Binance works without API keys for public data*

### **Step 6: Test Configuration**
```bash
# Test if configuration loads correctly
python -c "from trading_engine.core.config import TradingConfig; config = TradingConfig.load_from_toml('config/config.toml'); print('✅ Configuration loaded!')"
```

---

## 🚀 **RUNNING THE SYSTEM**

### **Step 7: Start the Dashboard**

**Method 1: Using Streamlit directly**
```bash
streamlit run streamlit_dashboard.py --server.port 8520
```

**Method 2: Using the run script**
```bash
python run_trading_engine.py --run
```

### **Step 8: Access the Dashboard**
- **Open browser** and go to: `http://localhost:8520`
- **Dashboard should load** with Northern Lights interface

---

## 🎯 **TESTING THE SYSTEM**

### **Step 9: Test Order Block Analysis**

**Test Forex (TwelveData):**
1. Select **"Forex"** market type
2. Choose **"EUR/USD"** symbol
3. Select **"4h"** timeframe
4. Click **"🔍 Analyze Order Blocks"**
5. Should see Order Blocks detected ✅

**Test Crypto (Binance):**
1. Select **"Cryptocurrency"** market type
2. Choose **"BTCUSDT"** symbol
3. Select **"4h"** timeframe
4. Click **"🔍 Analyze Order Blocks"**
5. Should see Order Blocks detected ✅

### **Step 10: Verify Features**
- **✅ 25 Forex pairs** available
- **✅ 18 Crypto pairs** available
- **✅ 14 timeframes** (1m to 1M)
- **✅ Order Block detection** working
- **✅ No API errors**

---

## 🔧 **TROUBLESHOOTING**

### **Common Issues & Solutions:**

**❌ "Module not found" errors:**
```bash
# Solution: Install missing dependencies
pip install streamlit pandas numpy asyncio aiohttp toml loguru
```

**❌ "TwelveData API error":**
```bash
# Solution: Check API key in config/config.toml
# Make sure apikey = "your_actual_api_key"
```

**❌ "Port already in use":**
```bash
# Solution: Use different port
streamlit run streamlit_dashboard.py --server.port 8521
```

**❌ "Configuration file not found":**
```bash
# Solution: Make sure config/config.toml exists
# Check file path and permissions
```

### **Getting Help:**
If your friend encounters issues:
1. **Check the error message** carefully
2. **Verify all files** are in correct locations
3. **Test internet connection** (needed for live data)
4. **Try different port** if dashboard won't start
5. **Contact you** with specific error messages

---

## 📊 **WHAT YOUR FRIEND WILL GET**

### **🌟 Full Trading Dashboard:**
- **Real-time Order Block detection**
- **43 trading pairs** (25 Forex + 18 Crypto)
- **14 timeframes** (1m to 1M)
- **Institutional-grade analysis**
- **TradingView compatible coordinates**

### **🎯 Key Features:**
- **Timeframe-adaptive analysis** (different sensitivity per TF)
- **Enhanced confluence scoring** (multi-factor analysis)
- **Dual data sources** (Binance + TwelveData)
- **Professional dashboard interface**
- **Live market data**

---

## 📁 **FILE SHARING METHODS**

### **Option 1: ZIP Archive**
1. **Compress entire folder** to ZIP
2. **Send via email/cloud** (Google Drive, Dropbox)
3. **Friend extracts** and follows setup steps

### **Option 2: GitHub Repository**
1. **Upload to GitHub** (public or private repo)
2. **Share repository link**
3. **Friend clones** with: `git clone [repo_url]`

### **Option 3: Cloud Storage**
1. **Upload to Google Drive/OneDrive**
2. **Share folder link**
3. **Friend downloads** entire folder

---

## ✅ **QUICK START CHECKLIST FOR YOUR FRIEND**

```
□ Download all files from you
□ Install Python 3.8+ 
□ Run: pip install -r requirements.txt
□ Get TwelveData API key (free)
□ Edit config/config.toml with API key
□ Run: streamlit run streamlit_dashboard.py --server.port 8522
□ Open: http://localhost:8520
□ Test Order Block analysis on EUR/USD 4h
□ Enjoy professional Order Block trading! 🚀
```

**🎉 Your friend will have the same powerful Order Block analysis system that you're using!**
