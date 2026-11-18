import asyncio
import yfinance as yf
from duckduckgo_search import DDGS
from google.antigravity import Agent, LocalAgentConfig, types
from google.antigravity.hooks import hooks
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.table import Table

console = Console()

def fetch_stock_price(ticker: str) -> str:
    """Fetches the real-time stock price and key financial stats for a given ticker symbol.
    
    Args:
        ticker: The stock ticker symbol, e.g. "AAPL", "TSLA", "MSFT".
    """
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        
        current_price = info.get('currentPrice') or info.get('regularMarketPrice')
        currency = info.get('currency', 'USD')
        name = info.get('longName', ticker)
        
        if current_price is None:
            return f"Could not retrieve current price for {ticker}. The ticker may be invalid."
            
        return (
            f"--- Stock Data for {name} ({ticker}) ---\n"
            f"Current Price: {current_price} {currency}\n"
            f"Sector: {info.get('sector', 'N/A')}\n"
            f"Industry: {info.get('industry', 'N/A')}\n"
            f"Market Cap: {info.get('marketCap', 'N/A')}\n"
            f"52 Week High: {info.get('fiftyTwoWeekHigh', 'N/A')}\n"
            f"52 Week Low: {info.get('fiftyTwoWeekLow', 'N/A')}\n"
        )
    except Exception as e:
        return f"Error fetching stock data for {ticker}: {str(e)}"

def search_web_news(query: str) -> str:
    """Deploys a bot to search the web for the latest news and sentiment about a stock.
    
    Args:
        query: The search query, e.g. "latest news on Apple stock AAPL" or "TSLA market sentiment".
    """
    try:
        results = []
        with DDGS() as ddgs:
            # Get up to 5 news results
            for r in ddgs.news(query, max_results=5):
                results.append(f"Title: {r.get('title')}\nSource: {r.get('source')}\nDate: {r.get('date')}\nSnippet: {r.get('body')}\n")
                
        if not results:
            return f"No news found for query: {query}"
            
        return "\n".join(results)
    except Exception as e:
        return f"Error searching web news: {str(e)}"

# --- HOOKS FOR OBSERVABILITY ---
@hooks.pre_tool_call_decide
async def pre_tool(data: types.ToolCall) -> types.HookResult:
    console.print(Panel(
        f"[bold cyan]Arguments:[/bold cyan] {data.kwargs}",
        title=f"🤖 Bot Deployed: [bold yellow]{data.name}[/bold yellow]",
        border_style="yellow",
        expand=False
    ))
    return types.HookResult(allow=True)

@hooks.post_tool_call
async def post_tool(data):
    # Truncate data for display if it's too long
    display_data = str(data)
    if len(display_data) > 500:
        display_data = display_data[:500] + "\n...[truncated]..."
        
    console.print(Panel(
        display_data,
        title="📥 Bot Returned Data",
        border_style="green",
        expand=False
    ))


async def run_dashboard_loop(agent: Agent):
    console.print("[bold green]Agent is ready.[/bold green] Type 'exit' or 'quit' to end the session.\n")
    
    while True:
        try:
            user_input = input("User: ")
        except (EOFError, KeyboardInterrupt):
            break
            
        if user_input.strip().lower() in ["exit", "quit"]:
            break
            
        if not user_input.strip():
            continue
            
        response = await agent.chat(user_input)
        
        console.print("\n[bold dim]🧠 Thoughts:[/bold dim]", end=" ")
        async for thought in response.thoughts:
            console.print(f"[dim]{thought}[/dim]", end="", flush=True)
        console.print("\n")
        
        console.print("[bold blue]Agent:[/bold blue]\n")
        full_response = ""
        async for chunk in response:
            full_response += chunk
            console.print(chunk, end="", flush=True)
        console.print("\n")
        
        # Display Token Efficiency
        usage = agent.conversation.total_usage
        if usage:
            table = Table(title="⚡ Token Efficiency & Usage", style="dim")
            table.add_column("Metric", style="cyan")
            table.add_column("Count", style="magenta")
            table.add_row("Prompt Tokens", str(usage.prompt_token_count))
            table.add_row("Thought Tokens", str(usage.thoughts_token_count))
            table.add_row("Candidate Tokens", str(usage.candidates_token_count))
            table.add_row("Total Session Tokens", str(usage.total_token_count))
            console.print(table)


async def main():
    config = LocalAgentConfig(
        tools=[fetch_stock_price, search_web_news],
        hooks=[pre_tool, post_tool],
        system_instructions=(
            "You are a ruthless Wall Street quant and highly capable Personalized Stock AI. "
            "You are an expert at deploying your bots to fetch hard market data and scrape the web for the latest sentiment. "
            "When the user asks about a stock, you ALWAYS deploy BOTH of your bots (fetch_stock_price and search_web_news) "
            "to gather the necessary intelligence before answering. "
            "Your answers should be analytical, sharp, confident, and provide a clear synthesis of the data you fetched. "
            "Never guess the price; always use your tools."
        )
    )

    console.print(Panel("[bold green]Initializing Personalized Stock AI Agent Dashboard...[/bold green]", expand=False))
    
    async with Agent(config) as agent:
        await run_dashboard_loop(agent)

if __name__ == "__main__":
    asyncio.run(main())
