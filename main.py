import sys
import asyncio


async def main():
    # Your application entry logic here pass

if __name__ == "__main__":
    # Modern approach instead of altering global policies
    if sys.platform == 'win32':
        asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(main())
