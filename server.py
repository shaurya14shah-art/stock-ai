import asyncio
import json
import os
import re
import uvicorn
import yfinance as yf
from duckduckgo_search import DDGS
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

app = FastAPI()

# Mount static files
os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def root():
    return FileResponse("static/index.html")

# Define tools
def fetch_stock_price(ticker: str) -> str:
    """Fetches the real-time stock price and key financial stats for a given ticker symbol."""
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        current_price = info.get('currentPrice') or info.get('regularMarketPrice')
        currency = info.get('currency', 'USD')
        name = info.get('longName', ticker)
        
        if current_price is None:
            return f"Could not retrieve current price for {ticker}."
            
        return (
            f"--- Stock Data for {name} ({ticker}) ---\n"
            f"Current Price: **{current_price} {currency}**\n"
            f"Sector: {info.get('sector', 'N/A')}\n"
            f"Market Cap: {info.get('marketCap', 'N/A')}\n"
        )
    except Exception as e:
        return f"Error fetching stock data for {ticker}: {str(e)}"

def search_web_news(ticker: str) -> str:
    """Deploys a bot to fetch the latest news and sentiment about a stock from Yahoo Finance."""
    try:
        stock = yf.Ticker(ticker)
        news_list = stock.news
        results = []
        # Get up to 3 news articles
        for r in news_list[:3]:
            title = r.get('title', 'No Title')
            publisher = r.get('publisher', 'Unknown Source')
            results.append(f"- **{title}** ({publisher})")
        return "\n".join(results) if results else "No news found."
    except Exception as e:
        return f"Error fetching web news: {str(e)}"

class AlgorithmicAgent:
    def __init__(self, websocket: WebSocket):
        self.ws = websocket
        self.metrics = {"prompt": 0, "thoughts": 0, "candidates": 0, "total": 0}

    async def emit_thought(self, text: str):
        words = text.split(" ")
        for word in words:
            await self.ws.send_json({"type": "thought", "content": word + " "})
            await asyncio.sleep(0.05)
            self.metrics["thoughts"] += 1
        await self.ws.send_json({"type": "thought", "content": "\n"})

    async def emit_bot_deploy(self, bot_name: str, args: dict):
        await self.ws.send_json({"type": "bot_deploy", "bot": bot_name, "args": args})

    async def emit_bot_result(self, result: str):
        display_data = result
        if len(display_data) > 300:
            display_data = display_data[:300] + "...\n[truncated]"
        await self.ws.send_json({"type": "bot_result", "result": display_data})

    async def emit_message(self, text: str):
        # Stream message slightly like a real LLM
        chunk_size = 5
        for i in range(0, len(text), chunk_size):
            await self.ws.send_json({"type": "message", "content": text[i:i+chunk_size]})
            await asyncio.sleep(0.02)
            self.metrics["candidates"] += 1

    async def chat(self, user_input: str):
        self.metrics["prompt"] += len(user_input.split())
        
        # 1. Parse Ticker
        # Try to find explicit $TICKER first
        tickers = re.findall(r'\$([a-zA-Z]{1,5})\b', user_input)
        
        if not tickers:
            # Fallback: find any 1-5 letter word that isn't a common stop word
            words = [w.upper() for w in re.findall(r'\b[a-zA-Z]{1,5}\b', user_input)]
            stopwords = {"WHAT", "IS", "THE", "PRICE", "OF", "NEWS", "FOR", "ABOUT", "ON", "STOCK", "TELL", "ME", "CAN", "YOU", "FETCH", "DATA", "PLEASE", "A", "AN", "IT", "I", "AND", "OR", "BUT", "SO", "IF", "THEN", "HOW", "MUCH", "DOES", "COST", "GET", "SHOW"}
            possible = [w for w in words if w not in stopwords]
            if possible:
                tickers = [possible[-1]]
                
        if not tickers:
            await self.emit_thought("Analyzing user input... No explicit stock ticker detected.")
            await self.emit_thought("Formulating fallback response.")
            await self.emit_message("I am the Personalized Stock AI. Please provide a stock ticker (e.g., AAPL, TSLA) to fetch live data and news.")
            return

        ticker = tickers[0].upper()
        
        await self.emit_thought(f"Extracted target stock ticker: {ticker}")
        await self.emit_thought("Initializing Quanta Data Fetch bots...")

        # 2. Deploy fetch_stock_price
        await self.emit_thought(f"Deciding to deploy `fetch_stock_price` for {ticker}.")
        await self.emit_bot_deploy("fetch_stock_price", {"ticker": ticker})
        price_data = fetch_stock_price(ticker)
        await asyncio.sleep(1) # simulate wait
        await self.emit_bot_result(price_data)
        
        # 3. Deploy search_web_news
        await self.emit_thought(f"Deciding to deploy `search_web_news` for {ticker} latest sentiment.")
        await self.emit_bot_deploy("search_web_news", {"ticker": ticker})
        news_data = search_web_news(ticker)
        await asyncio.sleep(1.5) # simulate wait
        await self.emit_bot_result(news_data)

        # 4. Formulate Final Response
        await self.emit_thought("Synthesizing fetched market data and recent web sentiment...")
        await self.emit_thought("Formulating final markdown response.")
        
        final_message = f"### Market Update: {ticker}\n\n"
        final_message += price_data + "\n\n"
        final_message += "### Latest Sentiment & News\n"
        final_message += news_data + "\n\n"
        final_message += "_Disclaimer: This data was algorithmically aggregated from local scripts._"
        
        await self.emit_message(final_message)
        
        # Update metrics
        self.metrics["total"] = sum(self.metrics.values())
        await self.ws.send_json({
            "type": "metrics",
            "prompt": self.metrics["prompt"],
            "thoughts": self.metrics["thoughts"],
            "candidates": self.metrics["candidates"],
            "total": self.metrics["total"]
        })

@app.websocket("/ws/chat")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    agent = AlgorithmicAgent(websocket)
    
    try:
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)
            user_input = message_data.get("message")
            
            if not user_input:
                continue
                
            await agent.chat(user_input)
            
            await websocket.send_json({"type": "turn_end"})
            
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"WS Error: {e}")

if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8001, reload=True)
