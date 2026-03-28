#!/usr/bin/env python3
"""Simple HTTP server for serving the frontend on port 3000"""

import http.server
import socketserver
import os
from pathlib import Path

PORT = 3000
DIRECTORY = Path(__file__).parent


class MyHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIRECTORY), **kwargs)

    def end_headers(self):
        """Add CORS headers to allow communication with API"""
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()

    def do_OPTIONS(self):
        """Handle preflight requests"""
        self.send_response(200)
        self.end_headers()


if __name__ == '__main__':
    os.chdir(DIRECTORY)
    with socketserver.TCPServer(('', PORT), MyHTTPRequestHandler) as httpd:
        print(f'🚀 Frontend server running at http://localhost:{PORT}')
        print(f'📁 Serving files from: {DIRECTORY}')
        print(f'⬇️  Make sure API is running at http://localhost:8000')
        print(f'\n✨ Open your browser and go to http://localhost:{PORT}')
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print('\n👋 Server stopped.')
