#!/usr/bin/env python3
"""
Tmux Remote Control Tool for ArvPuan
Uzaktan kontrol ve arka plan erişimi sağlayan tmux tabanlı araç
"""

import os
import sys
import json
import yaml
import argparse
import subprocess
import logging
import time
import signal
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import socket
import select
import tempfile
import hashlib
import base64
import hmac
import secrets
from dataclasses import dataclass, asdict
import asyncio
import websockets
from websockets.server import serve
import aiohttp
from aiohttp import web
import ssl

# Logging konfigürasyonu
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/tmux_remote.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

@dataclass
class SessionConfig:
    """Tmux oturum konfigürasyonu"""
    name: str
    user: str
    working_dir: str
    shell: str = "/bin/bash"
    environment: Dict[str, str] = None
    auto_start: bool = True
    persistent: bool = True
    
    def __post_init__(self):
        if self.environment is None:
            self.environment = {}

@dataclass
class SecurityConfig:
    """Güvenlik konfigürasyonu"""
    auth_token: str
    allowed_ips: List[str]
    rate_limit: int = 10  # Dakika başına maksimum istek
    command_whitelist: List[str] = None
    
    def __post_init__(self):
        if self.command_whitelist is None:
            self.command_whitelist = [
                "python", "python3", "bash", "sh",
                "cd", "ls", "pwd", "cat", "grep",
                "arvpuan", "checker.py", "runner.py"
            ]

class TmuxManager:
    """Tmux oturum yöneticisi"""
    
    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = config_path
        self.config = self.load_config()
        self.sessions: Dict[str, SessionConfig] = {}
        self.load_sessions()
        
    def load_config(self) -> Dict:
        """Yapılandırma dosyasını yükle"""
        config_path = Path(self.config_path)
        if config_path.exists():
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        return {
            'tmux': {
                'session_prefix': 'arvpuan_',
                'default_shell': '/bin/bash'
            },
            'security': {
                'auth_token': secrets.token_urlsafe(32),
                'allowed_ips': ['127.0.0.1', '::1']
            },
            'logging': {
                'level': 'INFO',
                'file': '/var/log/tmux_remote.log'
            }
        }
    
    def load_sessions(self):
        """Kayıtlı oturumları yükle"""
        sessions_file = Path("sessions.json")
        if sessions_file.exists():
            with open(sessions_file, 'r') as f:
                sessions_data = json.load(f)
                for name, data in sessions_data.items():
                    self.sessions[name] = SessionConfig(**data)
    
    def save_sessions(self):
        """Oturumları kaydet"""
        sessions_file = Path("sessions.json")
        sessions_data = {name: asdict(config) for name, config in self.sessions.items()}
        with open(sessions_file, 'w') as f:
            json.dump(sessions_data, f, indent=2)
    
    def start_session(self, session_name: str, command: str = None) -> bool:
        """Yeni tmux oturumu başlat"""
        try:
            if session_name in self.sessions:
                logger.warning(f"Session {session_name} already exists")
                return False
            
            # Tmux oturumu oluştur
            if command:
                cmd = ["tmux", "new-session", "-d", "-s", session_name, command]
            else:
                cmd = ["tmux", "new-session", "-d", "-s", session_name]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                logger.error(f"Failed to start session {session_name}: {result.stderr}")
                return False
            
            logger.info(f"Session {session_name} started successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error starting session {session_name}: {e}")
            return False
    
    def attach_session(self, session_name: str) -> bool:
        """Tmux oturumuna bağlan"""
        try:
            # Oturumun var olduğunu kontrol et
            cmd = ["tmux", "has-session", "-t", session_name]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                logger.error(f"Session {session_name} does not exist")
                return False
            
            # Oturuma bağlan
            subprocess.run(["tmux", "attach-session", "-t", session_name])
            return True
            
        except Exception as e:
            logger.error(f"Error attaching to session {session_name}: {e}")
            return False
    
    def exec_command(self, session_name: str, command: str) -> Tuple[bool, str]:
        """Tmux oturumunda komut çalıştır"""
        try:
            # Güvenlik kontrolü - komut beyaz listesi
            if not self.is_command_allowed(command):
                return False, "Command not allowed"
            
            # Tmux'te komut çalıştır
            cmd = ["tmux", "send-keys", "-t", session_name, command, "Enter"]
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                return False, result.stderr
            
            return True, "Command executed"
            
        except Exception as e:
            return False, str(e)
    
    def is_command_allowed(self, command: str) -> bool:
        """Komutun beyaz listede olup olmadığını kontrol et"""
        # Basit kontrol - komut beyaz listesinde başlıyor mu
        for allowed in self.config.get('security', {}).get('command_whitelist', []):
            if command.startswith(allowed):
                return True
        return False
    
    def list_sessions(self) -> List[str]:
        """Aktif tmux oturumlarını listele"""
        try:
            cmd = ["tmux", "list-sessions", "-F", "#{session_name}"]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0:
                return [s.strip() for s in result.stdout.split('\n') if s.strip()]
            return []
        except Exception as e:
            logger.error(f"Error listing sessions: {e}")
            return []
    
    def stop_session(self, session_name: str) -> bool:
        """Tmux oturumunu durdur"""
        try:
            cmd = ["tmux", "kill-session", "-t", session_name]
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                logger.info(f"Session {session_name} stopped")
                if session_name in self.sessions:
                    del self.sessions[session_name]
                    self.save_sessions()
                return True
            else:
                logger.error(f"Failed to stop session {session_name}: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"Error stopping session {session_name}: {e}")
            return False
    
    def get_session_logs(self, session_name: str, lines: int = 100) -> str:
        """Oturum loglarını al"""
        try:
            # Tmux buffer'ını oku
            cmd = ["tmux", "capture-pane", "-t", session_name, "-p", "-S", f"-{lines}"]
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                return result.stdout
            return ""
            
        except Exception as e:
            logger.error(f"Error getting logs for session {session_name}: {e}")
            return ""

class RemoteServer:
    """Uzaktan erişim sunucusu"""
    
    def __init__(self, tmux_manager: TmuxManager, host: str = "0.0.0.0", port: int = 8080):
        self.tmux_manager = tmux_manager
        self.host = host
        self.port = port
        self.app = web.Application()
        self.setup_routes()
        
    def setup_routes(self):
        """HTTP rotalarını ayarla"""
        self.app.router.add_post('/api/exec', self.handle_exec)
        self.app.router.add_get('/api/sessions', self.handle_list_sessions)
        self.app.router.add_post('/api/session/start', self.handle_start_session)
        self.app.router.add_post('/api/session/stop', self.handle_stop_session)
        self.app.router.add_get('/api/session/logs/{session_name}', self.handle_get_logs)
        self.app.router.add_get('/api/health', self.handle_health)
        
    async def handle_exec(self, request):
        """Komut çalıştırma isteğini işle"""
        try:
            data = await request.json()
            
            # Kimlik doğrulama
            if not self.authenticate(request):
                return web.json_response({"error": "Unauthorized"}, status=401)
            
            session_name = data.get('session')
            command = data.get('command')
            
            if not session_name or not command:
                return web.json_response({"error": "Missing session or command"}, status=400)
            
            success, message = self.tmux_manager.exec_command(session_name, command)
            
            if success:
                return web.json_response({"status": "success", "message": message})
            else:
                return web.json_response({"status": "error", "message": message}, status=400)
                
        except Exception as e:
            logger.error(f"Error in handle_exec: {e}")
            return web.json_response({"error": str(e)}, status=500)
    
    async def handle_list_sessions(self, request):
        """Oturum listeleme isteğini işle"""
        try:
            if not self.authenticate(request):
                return web.json_response({"error": "Unauthorized"}, status=401)
            
            sessions = self.tmux_manager.list_sessions()
            return web.json_response({"sessions": sessions})
            
        except Exception as e:
            logger.error(f"Error in handle_list_sessions: {e}")
            return web.json_response({"error": str(e)}, status=500)
    
    async def handle_start_session(self, request):
        """Oturum başlatma isteğini işle"""
        try:
            if not self.authenticate(request):
                return web.json_response({"error": "Unauthorized"}, status=401)
            
            data = await request.json()
            session_name = data.get('session_name')
            command = data.get('command')
            
            if not session_name:
                return web.json_response({"error": "Missing session_name"}, status=400)
            
            success = self.tmux_manager.start_session(session_name, command)
            
            if success:
                return web.json_response({"status": "success", "message": f"Session {session_name} started"})
            else:
                return web.json_response({"status": "error", "message": f"Failed to start session {session_name}"}, status=400)
                
        except Exception as e:
            logger.error(f"Error in handle_start_session: {e}")
            return web.json_response({"error": str(e)}, status=500)
    
    async def handle_stop_session(self, request):
        """Oturum durdurma isteğini işle"""
        try:
            if not self.authenticate(request):
                return web.json_response({"error": "Unauthorized"}, status=401)
            
            data = await request.json()
            session_name = data.get('session_name')
            
            if not session_name:
                return web.json_response({"error": "Missing session_name"}, status=400)
            
            success = self.tmux_manager.stop_session(session_name)
            
            if success:
                return web.json_response({"status": "success", "message": f"Session {session_name} stopped"})
            else:
                return web.json_response({"status": "error", "message": f"Failed to stop session {session_name}"}, status=400)
                
        except Exception as e:
            logger.error(f"Error in handle_stop_session: {e}")
            return web.json_response({"error": str(e)}, status=500)
    
    async def handle_get_logs(self, request):
        """Log alma isteğini işle"""
        try:
            if not self.authenticate(request):
                return web.json_response({"error": "Unauthorized"}, status=401)
            
            session_name = request.match_info['session_name']
            lines = int(request.query.get('lines', 100))
            
            logs = self.tmux_manager.get_session_logs(session_name, lines)
            
            return web.json_response({
                "session": session_name,
                "logs": logs,
                "timestamp": datetime.now().isoformat()
            })
            
        except Exception as e:
            logger.error(f"Error in handle_get_logs: {e}")
            return web.json_response({"error": str(e)}, status=500)
    
    async def handle_health(self, request):
        """Health check endpoint"""
        return web.json_response({
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "tmux_available": self.check_tmux_available()
        })
    
    def authenticate(self, request) -> bool:
        """HTTP isteğini kimlik doğrula"""
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return False
        
        # Bearer token kontrolü
        if auth_header.startswith('Bearer '):
            token = auth_header[7:]
            expected_token = self.tmux_manager.config.get('security', {}).get('auth_token')
            return token == expected_token
        
        return False
    
    def check_tmux_available(self) -> bool:
        """Tmux'in mevcut olup olmadığını kontrol et"""
        try:
            result = subprocess.run(["tmux", "-V"], capture_output=True, text=True)
            return result.returncode == 0
        except:
            return False
    
    async def start(self):
        """Sunucuyu başlat"""
        runner = web.AppRunner(self.app)
        await runner.setup()
        site = web.TCPSite(runner, self.host, self.port)
        await site.start()
        
        logger.info(f"Server started on http://{self.host}:{self.port}")
        
        # Sonsuz döngüde bekle
        while True:
            await asyncio.sleep(3600)

def main():
    """Ana fonksiyon"""
    parser = argparse.ArgumentParser(description="Tmux Remote Control Tool")
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Start session command
    start_parser = subparsers.add_parser("start", help="Start a new tmux session")
    start_parser.add_argument("--session", required=True, help="Session name")
    start_parser.add_argument("--command", help="Command to run in session")
    
    # Attach to session command
    attach_parser = subparsers.add_parser("attach", help="Attach to a tmux session")
    attach_parser.add_argument("--session", required=True, help="Session name")
    
    # Execute command in session
    exec_parser = subparsers.add_parser("exec", help="Execute command in tmux session")
    exec_parser.add_argument("--session", required=True, help="Session name")
    exec_parser.add_argument("--command", required=True, help="Command to execute")
    
    # List sessions command
    list_parser = subparsers.add_parser("list", help="List active tmux sessions")
    
    # Stop session command
    stop_parser = subparsers.add_parser("stop", help="Stop a tmux session")
    stop_parser.add_argument("--session", required=True, help="Session name")
    
    # Get logs command
    logs_parser = subparsers.add_parser("logs", help="Get session logs")
    logs_parser.add_argument("--session", required=True, help="Session name")
    logs_parser.add_argument("--lines", type=int, default=100, help="Number of lines")
    logs_parser.add_argument("--follow", action="store_true", help="Follow logs")
    
    # Server command
    server_parser = subparsers.add_parser("server", help="Start remote server")
    server_parser.add_argument("--host", default="0.0.0.0", help="Host to bind")
    server_parser.add_argument("--port", type=int, default=8080, help="Port to bind")
    
    # Status command
    status_parser = subparsers.add_parser("status", help="Check session status")
    status_parser.add_argument("--session", required=True, help="Session name")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # Tmux manager oluştur
    tmux_manager = TmuxManager()
    
    if args.command == "start":
        success = tmux_manager.start_session(args.session, args.command)
        if success:
            print(f"Session {args.session} started successfully")
        else:
            print(f"Failed to start session {args.session}")
            sys.exit(1)
            
    elif args.command == "attach":
        success = tmux_manager.attach_session(args.session)
        if not success:
            print(f"Failed to attach to session {args.session}")
            sys.exit(1)
            
    elif args.command == "exec":
        success, message = tmux_manager.exec_command(args.session, args.command)
        if success:
            print(f"Command executed: {message}")
        else:
            print(f"Failed to execute command: {message}")
            sys.exit(1)
            
    elif args.command == "list":
        sessions = tmux_manager.list_sessions()
        if sessions:
            print("Active sessions:")
            for session in sessions:
                print(f"  - {session}")
        else:
            print("No active sessions")
            
    elif args.command == "stop":
        success = tmux_manager.stop_session(args.session)
        if success:
            print(f"Session {args.session} stopped")
        else:
            print(f"Failed to stop session {args.session}")
            sys.exit(1)
            
    elif args.command == "logs":
        logs = tmux_manager.get_session_logs(args.session, args.lines)
        if logs:
            print(logs)
            
            if args.follow:
                # Logları takip et (basit implementasyon)
                try:
                    while True:
                        time.sleep(1)
                        new_logs = tmux_manager.get_session_logs(args.session, args.lines)
                        if new_logs != logs:
                            print(new_logs[len(logs):], end='')
                            logs = new_logs
                except KeyboardInterrupt:
                    pass
        else:
            print(f"No logs available for session {args.session}")
            
    elif args.command == "server":
        server = RemoteServer(tmux_manager, args.host, args.port)
        
        # SSL konfigürasyonu (opsiyonel)
        ssl_context = None
        if tmux_manager.config.get('server', {}).get('ssl_enabled', False):
            ssl_context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
            ssl_context.load_cert_chain(
                tmux_manager.config['server']['ssl_cert'],
                tmux_manager.config['server']['ssl_key']
            )
        
        # Async server başlat
        try:
            asyncio.run(server.start())
        except KeyboardInterrupt:
            logger.info("Server stopped by user")
            
    elif args.command == "status":
        sessions = tmux_manager.list_sessions()
        if args.session in sessions:
            print(f"Session {args.session} is active")
        else:
            print(f"Session {args.session} is not active")
            
    else:
        parser.print_help()
        sys.exit(1)

if __name__ == "__main__":
    main()