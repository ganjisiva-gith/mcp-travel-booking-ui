import asyncio
from uvicorn import Config, Server

# Import your actual app instance
from api.main import app


class WindowsReloadServer(Server):
    def run(self, sockets=None):
        # Explicitly force a fresh Proactor loop before serving
        loop = asyncio.ProactorEventLoop()
        asyncio.set_event_loop(loop)

        # Run the server under the safe Proactor architecture
        loop.run_until_complete(self.serve(sockets=sockets))


if __name__ == "__main__":
    config = Config(
        app=app,
        host="127.0.0.1",
        port=8000,
        reload=True
    )
    server = WindowsReloadServer(config=config)
    server.run()
