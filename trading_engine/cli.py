"""Command Line Interface for the Northern Lights Trading Engine."""

import asyncio
import sys
from pathlib import Path
from typing import Optional, Dict, Any

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.live import Live
from rich.layout import Layout
from rich.text import Text

from .core.config import TradingConfig, load_config
from .core.exceptions import TradingEngineError
from .data.data_reader import DataReader
from .analysis.cvd_analyzer import CVDAnalyzer
from .utils.config import print_config_summary, setup_directories
from .utils.logging_utils import setup_logging

app = typer.Typer(
    name="nl-trading",
    help="Northern Lights Trading Engine - Advanced algorithmic trading with Order Block strategies",
    add_completion=False
)

console = Console()


@app.command()
def run(
    config_file: Optional[str] = typer.Option(
        None, "--config", "-c", help="Path to configuration file"
    ),
    symbol: Optional[str] = typer.Option(
        None, "--symbol", "-s", help="Trading symbol (e.g., BTCUSDT)"
    ),
    source: Optional[str] = typer.Option(
        None, "--source", help="Data source: csv, binance, or twelvedata"
    ),
    interval: Optional[str] = typer.Option(
        None, "--interval", "-i", help="Candle interval (e.g., 4h)"
    ),
    limit: Optional[int] = typer.Option(
        None, "--limit", "-l", help="Number of candles to fetch"
    ),
    daemon: bool = typer.Option(
        False, "--daemon", "-d", help="Run in daemon mode (continuous analysis)"
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-v", help="Enable verbose logging"
    )
):
    """Run the trading engine analysis."""
    try:
        # Build overrides from CLI arguments
        overrides = {}
        if symbol:
            overrides['symbol'] = symbol
        if source:
            overrides['source'] = source
        if interval:
            overrides['interval'] = interval
        if limit:
            overrides['limit'] = limit
        
        # Load configuration
        config = load_config(config_file, overrides)
        
        # Setup logging
        log_level = "DEBUG" if verbose else config.logging.level
        setup_logging(level=log_level, format_type=config.logging.format)
        
        # Setup directories
        setup_directories(config)
        
        # Print configuration summary
        print_config_summary(config)
        
        if daemon:
            # Run in daemon mode
            asyncio.run(run_daemon(config))
        else:
            # Run single analysis
            asyncio.run(run_single_analysis(config))
            
    except TradingEngineError as e:
        console.print(f"[red]Trading Engine Error: {e}[/red]")
        sys.exit(1)
    except KeyboardInterrupt:
        console.print("\n[yellow]Analysis interrupted by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"[red]Unexpected error: {e}[/red]")
        if verbose:
            console.print_exception()
        sys.exit(1)


@app.command()
def test_connection(
    config_file: Optional[str] = typer.Option(
        None, "--config", "-c", help="Path to configuration file"
    ),
    source: Optional[str] = typer.Option(
        None, "--source", help="Data source to test"
    )
):
    """Test connection to data source."""
    try:
        overrides = {}
        if source:
            overrides['source'] = source
        
        config = load_config(config_file, overrides)
        setup_logging(level="INFO")
        
        console.print(f"[blue]Testing connection to {config.source} data source...[/blue]")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task("Testing connection...", total=None)
            
            async def test():
                reader = DataReader(config)
                return await reader.test_connection()
            
            success = asyncio.run(test())
        
        if success:
            console.print("[green]✓ Connection successful![/green]")
        else:
            console.print("[red]✗ Connection failed![/red]")
            sys.exit(1)
            
    except Exception as e:
        console.print(f"[red]Connection test failed: {e}[/red]")
        sys.exit(1)


@app.command()
def config_info(
    config_file: Optional[str] = typer.Option(
        None, "--config", "-c", help="Path to configuration file"
    )
):
    """Show configuration information."""
    try:
        config = load_config(config_file)
        print_config_summary(config)
        
        # Show additional details
        info_table = Table(title="Configuration Details", show_header=True)
        info_table.add_column("Category", style="cyan")
        info_table.add_column("Details", style="green")
        
        info_table.add_row("Cache Directory", config.cache.cache_dir)
        info_table.add_row("Trade Cache File", config.cache.trade_cache_file)
        info_table.add_row("Min Candles", str(config.analysis.min_candle_count))
        info_table.add_row("Analysis Candles", str(config.analysis.tail_analysis_candles))
        info_table.add_row("Refresh Interval", f"{config.dashboard.refresh_interval}s")
        
        console.print(info_table)
        
    except Exception as e:
        console.print(f"[red]Failed to load configuration: {e}[/red]")
        sys.exit(1)


@app.command()
def create_sample_data(
    output_file: str = typer.Argument(..., help="Output CSV file path"),
    num_candles: int = typer.Option(100, "--count", "-n", help="Number of candles to generate"),
    symbol: str = typer.Option("BTCUSDT", "--symbol", "-s", help="Symbol for sample data")
):
    """Create sample CSV data for testing."""
    try:
        from .data.csv_reader import CSVReader
        
        console.print(f"[blue]Creating sample data: {num_candles} candles for {symbol}[/blue]")
        
        CSVReader.create_sample_csv(output_file, num_candles)
        
        console.print(f"[green]✓ Sample data created: {output_file}[/green]")
        
    except Exception as e:
        console.print(f"[red]Failed to create sample data: {e}[/red]")
        sys.exit(1)


async def run_single_analysis(config: TradingConfig):
    """Run a single analysis cycle."""
    console.print("[blue]Starting single analysis...[/blue]")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        
        # Read data
        data_task = progress.add_task("Reading market data...", total=None)
        reader = DataReader(config)
        candles = await reader.read_data()
        progress.update(data_task, description=f"✓ Read {len(candles)} candles")
        
        if len(candles) < config.analysis.min_candle_count:
            console.print(f"[yellow]Warning: Only {len(candles)} candles available, minimum {config.analysis.min_candle_count} recommended[/yellow]")
        
        # CVD Analysis
        cvd_task = progress.add_task("Computing CVD analysis...", total=None)
        cvd_analyzer = CVDAnalyzer()
        cvd_series = cvd_analyzer.compute_cvd(candles)
        cvd_stats = cvd_analyzer.get_cvd_statistics(candles)
        progress.update(cvd_task, description="✓ CVD analysis complete")
    
    # Display results
    display_analysis_results(candles, cvd_stats, config)


async def run_daemon(config: TradingConfig):
    """Run the trading engine in daemon mode."""
    console.print("[blue]Starting daemon mode...[/blue]")
    console.print(f"[dim]Refresh interval: {config.dashboard.refresh_interval} seconds[/dim]")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")
    
    iteration = 0
    
    try:
        while True:
            iteration += 1
            
            console.print(f"[cyan]--- Analysis Iteration {iteration} ---[/cyan]")
            
            try:
                await run_single_analysis(config)
            except Exception as e:
                console.print(f"[red]Analysis failed: {e}[/red]")
            
            console.print(f"[dim]Waiting {config.dashboard.refresh_interval} seconds...[/dim]\n")
            await asyncio.sleep(config.dashboard.refresh_interval)
            
    except KeyboardInterrupt:
        console.print("\n[yellow]Daemon stopped by user[/yellow]")


def display_analysis_results(candles, cvd_stats, config):
    """Display analysis results in a formatted table."""
    
    # Latest candle info
    latest_candle = candles[-1] if candles else None
    
    # Create main results table
    results_table = Table(title="Analysis Results", show_header=True, header_style="bold magenta")
    results_table.add_column("Metric", style="cyan", no_wrap=True)
    results_table.add_column("Value", style="green")
    
    if latest_candle:
        results_table.add_row("Latest Price", f"{latest_candle.close:.4f}")
        results_table.add_row("Latest Volume", f"{latest_candle.volume:,}")
        results_table.add_row("Price Change", f"{latest_candle.change_percent:.2f}%")
        results_table.add_row("Candle Type", "🟢 Bullish" if latest_candle.is_bullish else "🔴 Bearish")
    
    results_table.add_row("Total Candles", f"{len(candles):,}")
    
    if cvd_stats:
        results_table.add_row("Latest CVD", f"{cvd_stats.get('latest_cvd', 0):.2f}")
        results_table.add_row("CVD Range", f"{cvd_stats.get('min_cvd', 0):.2f} to {cvd_stats.get('max_cvd', 0):.2f}")
        results_table.add_row("Positive Deltas", f"{cvd_stats.get('positive_delta_pct', 0):.1f}%")
        results_table.add_row("Negative Deltas", f"{cvd_stats.get('negative_delta_pct', 0):.1f}%")
    
    console.print(Panel(results_table, title=f"Analysis for {config.symbol}", border_style="blue"))
    
    # Show recent candles
    if len(candles) >= 5:
        recent_table = Table(title="Recent Candles", show_header=True)
        recent_table.add_column("Time", style="dim")
        recent_table.add_column("Open", style="cyan")
        recent_table.add_column("High", style="green")
        recent_table.add_column("Low", style="red")
        recent_table.add_column("Close", style="yellow")
        recent_table.add_column("Volume", style="blue")
        recent_table.add_column("Type", style="bold")
        
        for candle in candles[-5:]:
            candle_type = "🟢" if candle.is_bullish else "🔴" if candle.is_bearish else "⚪"
            recent_table.add_row(
                candle.timestamp[-8:] if len(candle.timestamp) > 8 else candle.timestamp,
                f"{candle.open:.4f}",
                f"{candle.high:.4f}",
                f"{candle.low:.4f}",
                f"{candle.close:.4f}",
                f"{candle.volume:,}",
                candle_type
            )
        
        console.print(recent_table)


def main():
    """Main entry point for the CLI."""
    app()


if __name__ == "__main__":
    main()
