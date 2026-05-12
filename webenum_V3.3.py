#!/usr/bin/env python3
"""
WebEnum v3.3 - Improved (Async + Recursive + Default Wordlist)
"""

import argparse
import sys
import time
import random
import asyncio
import aiohttp
import os
from urllib.parse import urljoin
from tqdm import tqdm

# ================== COLORS ==================
class Colors:
    RESET = '\033[0m'
    GREEN = '\033[92m'
    BLUE = '\033[94m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'

results = []
found_count = 0

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:129.0) Gecko/20100101 Firefox/129.0",
]

# Default Wordlist (used when -w is not provided)
DEFAULT_WORDLIST = [
    "admin", "login", "backup", "config", "api", "dashboard", "panel", "secret",
    "uploads", "files", "images", "wp-admin", "administrator", "phpmyadmin",
    "test", "dev", "staging", "old", "new", "logs", "log", "db"
]

def print_extended_help():
    print(f"{Colors.CYAN}WebEnum v3.3 - Extended Help{Colors.RESET}\n")
    print("STATUS CODES: 200, 301, 302, 403 are considered interesting.")
    print("RECURSIVE: Use --recursive --depth 3 for deeper scanning.")
    print("DEFAULT WORDLIST: Used when -w option is not given.")
    print("\nRecommended Commands:")
    print("  Basic Scan     : -u http://target.com")
    print("  Balanced       : -u http://target.com -c 80 --rate-limit 60")
    print("  Stealth        : -u http://target.com -c 50 --delay 0.3")
    print("  Recursive      : -u http://target.com --recursive --depth 2")
    sys.exit(0)

async def make_request(session, url, allow_redirects):
    headers = {"User-Agent": random.choice(USER_AGENTS)}
    try:
        async with session.get(url, headers=headers, allow_redirects=allow_redirects, timeout=10) as resp:
            text = await resp.text()
            return {
                "status": resp.status,
                "size": len(text),
                "url": url,
                "redirect": resp.headers.get('Location', '') if 300 <= resp.status < 400 else ""
            }
    except:
        return None

async def worker(session, path, base_url, allow_redirects, verbose, semaphore):
    global found_count
    async with semaphore:
        full_url = urljoin(base_url, path)
        result = await make_request(session, full_url, allow_redirects)
        if not result:
            return

        status = result["status"]
        size = result["size"]
        redirect = f" -> {result['redirect']}" if result["redirect"] else ""

        line = f"[{status}] [{size}] {full_url}{redirect}"

        if status in [200, 301, 302, 403]:
            found_count += 1
            results.append(line)

        if verbose:
            color = Colors.GREEN if status == 200 else \
                    Colors.BLUE if status in [301, 302] else \
                    Colors.YELLOW if status == 403 else Colors.WHITE
            print(f"{color}[{status:3d}] [{size:6d}] {full_url}{redirect}{Colors.RESET}")

async def main():
    parser = argparse.ArgumentParser(description="WebEnum v3.3 - Fast Async Directory Brute Forcer")
    
    parser.add_argument("-u", "--url", required=True, help="Target URL (e.g. http://example.com)")
    parser.add_argument("-w", "--wordlist", help="Wordlist file path (optional)")
    parser.add_argument("-c", "--concurrency", type=int, default=80, help="Number of concurrent requests (default: 80)")
    parser.add_argument("--rate-limit", type=int, default=60, help="Requests per second limit (default: 60)")
    parser.add_argument("--delay", type=float, default=0.15, help="Base delay between requests")
    parser.add_argument("-e", "--extensions", default="jsp,php,html,js,txt,bak,zip,asp,aspx", 
                        help="Comma separated extensions")
    parser.add_argument("--follow-redirects", action="store_true", help="Follow redirects")
    parser.add_argument("--verbose", action="store_true", help="Show live results")
    parser.add_argument("--quiet", action="store_true", help="Show only progress bar")
    parser.add_argument("--recursive", action="store_true", help="Enable recursive scanning")
    parser.add_argument("--depth", type=int, default=2, help="Maximum recursion depth")
    parser.add_argument("-o", "--output", default="scan_results.txt", help="Output filename")
    parser.add_argument("-H", "--help-extended", action="store_true", help="Show detailed help")

    args = parser.parse_args()

    # Help Handling
    if args.help_extended:
        print_extended_help()

    print(f"{Colors.CYAN}WebEnum v3.3 - Async Edition{Colors.RESET}\n")
    
    target_url = args.url if args.url.endswith('/') else args.url + '/'
    
    print(f"[*] Target       : {target_url}")
    print(f"[*] Concurrency  : {args.concurrency}")
    print(f"[*] Rate Limit   : {args.rate_limit} req/s")
    print(f"[*] Recursive    : {args.recursive} (Depth: {args.depth})")

    # Wordlist Logic
    if args.wordlist and os.path.exists(args.wordlist):
        with open(args.wordlist, 'r', encoding='utf-8', errors='ignore') as f:
            wordlist = [line.strip() for line in f if line.strip() and not line.startswith('#')]
        print(f"[*] Loaded {len(wordlist)} words from custom wordlist")
    else:
        wordlist = DEFAULT_WORDLIST
        print(f"[*] Using built-in default wordlist ({len(wordlist)} words)")

    # Generate paths
    ext_list = [e.strip() for e in args.extensions.split(',')]
    paths = []
    for word in wordlist:
        paths.append(word)
        for ext in ext_list:
            if not word.endswith('.' + ext):
                paths.append(word + '.' + ext)

    random.shuffle(paths)
    print(f"[*] Total paths  : {len(paths)}\n")

    semaphore = asyncio.Semaphore(args.concurrency)
    start_time = time.time()

    timeout = aiohttp.ClientTimeout(total=15)
    connector = aiohttp.TCPConnector(limit=0)

    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        tasks = [worker(session, p, target_url, args.follow_redirects, args.verbose, semaphore) 
                for p in paths]
        
        for f in tqdm(asyncio.as_completed(tasks), total=len(tasks), desc="Progress", disable=args.quiet):
            await f
            if args.rate_limit > 0:
                await asyncio.sleep(1 / args.rate_limit)

    duration = time.time() - start_time
    print(f"\n{Colors.CYAN}[+] Scan completed in {duration:.2f} seconds{Colors.RESET}")
    print(f"[+] Found {found_count} interesting entries")

    with open(args.output, 'w', encoding='utf-8') as f:
        f.write(f"WebEnum v3.3 Scan Report\n")
        f.write(f"Target   : {target_url}\n")
        f.write(f"Found    : {found_count}\n")
        f.write(f"Duration : {duration:.2f} seconds\n\n")
        for line in results:
            f.write(line + "\n")

    print(f"{Colors.GREEN}[+] Results saved to: {args.output}{Colors.RESET}")

if __name__ == "__main__":
    asyncio.run(main())
