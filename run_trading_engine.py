#!/usr/bin/env python3
"""
Quick start script for the Northern Lights Trading Engine.
This script provides an easy way to run the trading engine with different configurations.
"""

import sys
import subprocess
import argparse
from pathlib import Path


def install_dependencies():
    """Install required dependencies."""
    print("📦 Installing dependencies...")
    
    dependencies = [
        "pydantic", "pydantic-settings", "toml", "pandas", "numpy", 
        "aiohttp", "requests", "loguru", "rich", "typer"
    ]
    
    try:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "--upgrade"
        ] + dependencies)
        print("✅ Dependencies installed successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        return False


def create_sample_data(filename="sample_data.csv", count=100):
    """Create sample data for testing."""
    print(f"📊 Creating sample data: {filename} with {count} candles...")
    
    try:
        subprocess.check_call([
            sys.executable, "-m", "trading_engine.cli", 
            "create-sample-data", filename, "--count", str(count)
        ])
        print(f"✅ Sample data created: {filename}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to create sample data: {e}")
        return False


def run_analysis(config_file="config/config.toml", daemon=False, verbose=False):
    """Run the trading engine analysis."""
    print("🚀 Starting Northern Lights Trading Engine...")
    
    cmd = [sys.executable, "-m", "trading_engine.cli", "run"]
    
    if config_file and Path(config_file).exists():
        cmd.extend(["--config", config_file])
    
    if daemon:
        cmd.append("--daemon")
        print("🔄 Running in daemon mode (continuous analysis)")
    
    if verbose:
        cmd.append("--verbose")
    
    try:
        subprocess.check_call(cmd)
    except subprocess.CalledProcessError as e:
        print(f"❌ Analysis failed: {e}")
        return False
    except KeyboardInterrupt:
        print("\n⏹️  Analysis stopped by user")
        return True
    
    return True


def test_system():
    """Run system tests."""
    print("🧪 Running system tests...")
    
    try:
        subprocess.check_call([sys.executable, "test_system.py"])
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Tests failed: {e}")
        return False


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Northern Lights Trading Engine - Quick Start Script",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run_trading_engine.py --setup                    # Install dependencies and create sample data
  python run_trading_engine.py --test                     # Run system tests
  python run_trading_engine.py --run                      # Run single analysis
  python run_trading_engine.py --run --daemon             # Run in daemon mode
  python run_trading_engine.py --sample --count 200       # Create 200 sample candles
        """
    )
    
    parser.add_argument("--setup", action="store_true", 
                       help="Install dependencies and create sample data")
    parser.add_argument("--test", action="store_true", 
                       help="Run system tests")
    parser.add_argument("--run", action="store_true", 
                       help="Run the trading engine analysis")
    parser.add_argument("--sample", action="store_true", 
                       help="Create sample data only")
    parser.add_argument("--daemon", action="store_true", 
                       help="Run in daemon mode (continuous analysis)")
    parser.add_argument("--verbose", action="store_true", 
                       help="Enable verbose logging")
    parser.add_argument("--config", default="config/config.toml", 
                       help="Configuration file path")
    parser.add_argument("--count", type=int, default=100, 
                       help="Number of sample candles to create")
    parser.add_argument("--sample-file", default="sample_data.csv", 
                       help="Sample data filename")
    
    args = parser.parse_args()
    
    # Show banner
    print("=" * 70)
    print("🌟 Northern Lights Trading Engine - Quick Start")
    print("   Advanced Order Block Trading with Market Structure Analysis")
    print("=" * 70)
    
    success = True
    
    if args.setup:
        print("\n🔧 Setting up the trading engine...")
        success &= install_dependencies()
        if success:
            success &= create_sample_data(args.sample_file, args.count)
        if success:
            print("\n✅ Setup completed successfully!")
            print("\nNext steps:")
            print("1. python run_trading_engine.py --test    # Run tests")
            print("2. python run_trading_engine.py --run     # Run analysis")
    
    elif args.test:
        success = test_system()
        if success:
            print("\n✅ All tests passed! System is ready to use.")
    
    elif args.sample:
        success = create_sample_data(args.sample_file, args.count)
    
    elif args.run:
        # Ensure sample data exists if using CSV
        config_path = Path(args.config)
        if config_path.exists():
            # Check if config uses CSV and sample data doesn't exist
            try:
                with open(config_path, 'r') as f:
                    config_content = f.read()
                    if 'source = "csv"' in config_content and not Path(args.sample_file).exists():
                        print(f"📊 Sample data not found, creating {args.sample_file}...")
                        create_sample_data(args.sample_file, args.count)
            except Exception:
                pass
        
        success = run_analysis(args.config, args.daemon, args.verbose)
    
    else:
        # Default: show help and run basic setup
        parser.print_help()
        print("\n" + "=" * 70)
        print("🚀 Quick Start Options:")
        print("  --setup    Install dependencies and create sample data")
        print("  --test     Run system tests")
        print("  --run      Run the trading engine")
        print("=" * 70)
        
        # Ask user what they want to do
        print("\nWhat would you like to do?")
        print("1. Setup (install dependencies + create sample data)")
        print("2. Run tests")
        print("3. Run analysis")
        print("4. Exit")
        
        try:
            choice = input("\nEnter choice (1-4): ").strip()
            
            if choice == "1":
                success &= install_dependencies()
                if success:
                    success &= create_sample_data(args.sample_file, args.count)
            elif choice == "2":
                success = test_system()
            elif choice == "3":
                success = run_analysis(args.config, False, False)
            elif choice == "4":
                print("👋 Goodbye!")
                return 0
            else:
                print("❌ Invalid choice")
                return 1
                
        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            return 0
    
    if success:
        print("\n🎉 Operation completed successfully!")
        return 0
    else:
        print("\n❌ Operation failed!")
        return 1


if __name__ == "__main__":
    sys.exit(main())
