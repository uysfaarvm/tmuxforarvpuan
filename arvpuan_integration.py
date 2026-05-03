#!/usr/bin/env python3
"""
ArvPuan Integration Module for Tmux Remote Control
ArvPuan sistemiyle entegrasyon sağlar
"""

import os
import sys
import json
import yaml
import logging
import subprocess
import threading
import time
import signal
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
import queue
import tempfile
import shutil

# Logging konfigürasyonu
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ArvPuanIntegration:
    """ArvPuan sistemiyle entegrasyon sınıfı"""
    
    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = config_path
        self.config = self.load_config()
        self.sessions: Dict[str, Dict] = {}
        self.command_queue = queue.Queue()
        self.results_queue = queue.Queue()
        self.worker_thread = None
        self.running = False
        
    def load_config(self) -> Dict:
        """Yapılandırma dosyasını yükle"""
        config_path = Path(self.config_path)
        if config_path.exists():
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        return {}
    
    def start_arvpuan_session(self, session_name: str, cookie: str = None, 
                              cards_file: str = None, proxy: str = None) -> bool:
        """ArvPuan oturumu başlat"""
        try:
            # Komut oluştur
            cmd_parts = ["python", "-m", "arvpuanv1.runner"]
            
            if cookie:
                cmd_parts.extend(["--cookie", cookie])
            
            if cards_file:
                cmd_parts.extend(["--cards", cards_file])
            
            if proxy:
                cmd_parts.extend(["--proxy", proxy])
            
            # Varsayılan ayarlar
            cmd_parts.extend([
                "--delay", str(self.config.get('arvpuan', {}).get('default_delay', 20.0)),
                "--threads", "1"
            ])
            
            cmd = " ".join(cmd_parts)
            
            # Tmux oturumu başlat
            from remote_control import TmuxManager
            tmux_manager = TmuxManager()
            
            success = tmux_manager.start_session(session_name, cmd)
            
            if success:
                self.sessions[session_name] = {
                    'started_at': datetime.now().isoformat(),
                    'command': cmd,
                    'status': 'running',
                    'cookie': cookie,
                    'cards_file': cards_file,
                    'proxy': proxy
                }
                logger.info(f"ArvPuan session {session_name} started")
                return True
            else:
                logger.error(f"Failed to start ArvPuan session {session_name}")
                return False
                
        except Exception as e:
            logger.error(f"Error starting ArvPuan session {session_name}: {e}")
            return False
    
    def stop_arvpuan_session(self, session_name: str) -> bool:
        """ArvPuan oturumunu durdur"""
        try:
            from remote_control import TmuxManager
            tmux_manager = TmuxManager()
            
            success = tmux_manager.stop_session(session_name)
            
            if success and session_name in self.sessions:
                self.sessions[session_name]['status'] = 'stopped'
                self.sessions[session_name]['stopped_at'] = datetime.now().isoformat()
                logger.info(f"ArvPuan session {session_name} stopped")
                return True
            else:
                logger.error(f"Failed to stop ArvPuan session {session_name}")
                return False
                
        except Exception as e:
            logger.error(f"Error stopping ArvPuan session {session_name}: {e}")
            return False
    
    def get_session_status(self, session_name: str) -> Dict:
        """Oturum durumunu al"""
        try:
            from remote_control import TmuxManager
            tmux_manager = TmuxManager()
            
            sessions = tmux_manager.list_sessions()
            is_active = session_name in sessions
            
            status = {
                'session': session_name,
                'active': is_active,
                'in_sessions_db': session_name in self.sessions
            }
            
            if session_name in self.sessions:
                status.update(self.sessions[session_name])
            
            # Logları kontrol et
            logs = tmux_manager.get_session_logs(session_name, lines=10)
            if logs:
                status['recent_logs'] = logs.split('\n')[-5:]  # Son 5 satır
            
            return status
            
        except Exception as e:
            logger.error(f"Error getting session status {session_name}: {e}")
            return {'session': session_name, 'error': str(e)}
    
    def batch_check_cards(self, session_name: str, cards: List[str], 
                         cookie: str = None, proxy: str = None) -> bool:
        """Toplu kart kontrolü başlat"""
        try:
            # Geçici dosya oluştur
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
                for card in cards:
                    f.write(card + '\n')
                cards_file = f.name
            
            # Oturumu başlat
            return self.start_arvpuan_session(
                session_name=session_name,
                cookie=cookie,
                cards_file=cards_file,
                proxy=proxy
            )
            
        except Exception as e:
            logger.error(f"Error in batch check: {e}")
            return False
    
    def export_results(self, session_name: str, output_type: str = "all") -> Optional[str]:
        """Sonuçları dışa aktar"""
        try:
            if session_name not in self.sessions:
                logger.error(f"Session {session_name} not found")
                return None
            
            # Logları al
            from remote_control import TmuxManager
            tmux_manager = TmuxManager()
            
            logs = tmux_manager.get_session_logs(session_name, lines=1000)
            
            if not logs:
                logger.warning(f"No logs found for session {session_name}")
                return None
            
            # Sonuçları parse et (basit regex)
            import re
            
            # LIVE kartları bul
            live_pattern = r"LIVE.*?(\d{16})"
            live_cards = re.findall(live_pattern, logs)
            
            # Tüm sonuçları bul
            result_pattern = r"(LIVE|DEAD|ERROR).*?(\d{16}.*?)(?=\n|$)"
            all_results = re.findall(result_pattern, logs)
            
            # Çıktı dosyası oluştur
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            if output_type == "lives":
                output_file = f"lives_{session_name}_{timestamp}.txt"
                with open(output_file, 'w') as f:
                    for card in live_cards:
                        f.write(card + '\n')
            else:  # all
                output_file = f"results_{session_name}_{timestamp}.txt"
                with open(output_file, 'w') as f:
                    for result_type, result_data in all_results:
                        f.write(f"{result_type}: {result_data}\n")
            
            logger.info(f"Results exported to {output_file}")
            return output_file
            
        except Exception as e:
            logger.error(f"Error exporting results: {e}")
            return None
    
    def monitor_sessions(self, callback: Callable = None):
        """Oturumları izle"""
        try:
            from remote_control import TmuxManager
            tmux_manager = TmuxManager()
            
            active_sessions = tmux_manager.list_sessions()
            
            for session_name in list(self.sessions.keys()):
                is_active = session_name in active_sessions
                was_active = self.sessions[session_name].get('status') == 'running'
                
                if is_active != was_active:
                    self.sessions[session_name]['status'] = 'running' if is_active else 'stopped'
                    
                    if callback:
                        callback(session_name, is_active)
                    
                    logger.info(f"Session {session_name} status changed to {'active' if is_active else 'inactive'}")
            
            return active_sessions
            
        except Exception as e:
            logger.error(f"Error monitoring sessions: {e}")
            return []
    
    def start_worker(self):
        """Arka plan çalışanı başlat"""
        self.running = True
        self.worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self.worker_thread.start()
        logger.info("Worker thread started")
    
    def stop_worker(self):
        """Arka plan çalışanını durdur"""
        self.running = False
        if self.worker_thread:
            self.worker_thread.join(timeout=5)
        logger.info("Worker thread stopped")
    
    def _worker_loop(self):
        """Çalışan döngüsü"""
        while self.running:
            try:
                # Komutları işle
                if not self.command_queue.empty():
                    command = self.command_queue.get_nowait()
                    self._process_command(command)
                
                # Oturumları izle
                self.monitor_sessions()
                
                # Sonuçları işle
                if not self.results_queue.empty():
                    result = self.results_queue.get_nowait()
                    self._process_result(result)
                
                time.sleep(5)  # 5 saniye bekle
                
            except Exception as e:
                logger.error(f"Error in worker loop: {e}")
                time.sleep(10)
    
    def _process_command(self, command: Dict):
        """Komutu işle"""
        try:
            cmd_type = command.get('type')
            
            if cmd_type == 'start_session':
                self.start_arvpuan_session(
                    session_name=command['session_name'],
                    cookie=command.get('cookie'),
                    cards_file=command.get('cards_file'),
                    proxy=command.get('proxy')
                )
                
            elif cmd_type == 'stop_session':
                self.stop_arvpuan_session(command['session_name'])
                
            elif cmd_type == 'batch_check':
                self.batch_check_cards(
                    session_name=command['session_name'],
                    cards=command['cards'],
                    cookie=command.get('cookie'),
                    proxy=command.get('proxy')
                )
                
            elif cmd_type == 'export_results':
                output_file = self.export_results(
                    session_name=command['session_name'],
                    output_type=command.get('output_type', 'all')
                )
                
                if output_file and 'callback' in command:
                    command['callback'](output_file)
                    
        except Exception as e:
            logger.error(f"Error processing command: {e}")
    
    def _process_result(self, result: Dict):
        """Sonucu işle"""
        # Sonuç işleme mantığı
        logger.info(f"Processing result: {result.get('type', 'unknown')}")
    
    def get_statistics(self) -> Dict:
        """İstatistikleri al"""
        try:
            total_sessions = len(self.sessions)
            active_sessions = sum(1 for s in self.sessions.values() if s.get('status') == 'running')
            
            # Kart istatistikleri (basit tahmin)
            total_cards_checked = 0
            live_cards_found = 0
            
            for session_name, session_data in self.sessions.items():
                # Loglardan kart sayısını tahmin et
                from remote_control import TmuxManager
                tmux_manager = TmuxManager()
                
                logs = tmux_manager.get_session_logs(session_name, lines=100)
                if logs:
                    import re
                    live_matches = len(re.findall(r"LIVE", logs))
                    total_matches = len(re.findall(r"(LIVE|DEAD|ERROR)", logs))
                    
                    live_cards_found += live_matches
                    total_cards_checked += total_matches
            
            return {
                'total_sessions': total_sessions,
                'active_sessions': active_sessions,
                'total_cards_checked': total_cards_checked,
                'live_cards_found': live_cards_found,
                'success_rate': (live_cards_found / total_cards_checked * 100) if total_cards_checked > 0 else 0,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting statistics: {e}")
            return {'error': str(e)}

def main():
    """Ana fonksiyon"""
    import argparse
    
    parser = argparse.ArgumentParser(description="ArvPuan Integration Tool")
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Start session command
    start_parser = subparsers.add_parser("start", help="Start ArvPuan session")
    start_parser.add_argument("--session", required=True, help="Session name")
    start_parser.add_argument("--cookie", help="Cookie for ArvPuan")
    start_parser.add_argument("--cards-file", help="Cards file path")
    start_parser.add_argument("--proxy", help="Proxy URL")
    
    # Stop session command
    stop_parser = subparsers.add_parser("stop", help="Stop ArvPuan session")
    stop_parser.add_argument("--session", required=True, help="Session name")
    
    # Status command
    status_parser = subparsers.add_parser("status", help="Check session status")
    status_parser.add_argument("--session", required=True, help="Session name")
    
    # Batch check command
    batch_parser = subparsers.add_parser("batch", help="Batch check cards")
    batch_parser.add_argument("--session", required=True, help="Session name")
    batch_parser.add_argument("--cards-file", required=True, help="Cards file path")
    batch_parser.add_argument("--cookie", help="Cookie for ArvPuan")
    batch_parser.add_argument("--proxy", help="Proxy URL")
    
    # Export command
    export_parser = subparsers.add_parser("export", help="Export results")
    export_parser.add_argument("--session", required=True, help="Session name")
    export_parser.add_argument("--type", choices=["lives", "all"], default="all", help="Export type")
    
    # Statistics command
    stats_parser = subparsers.add_parser("stats", help="Get statistics")
    
    # Monitor command
    monitor_parser = subparsers.add_parser("monitor", help="Monitor sessions")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # ArvPuan integration oluştur
    integration = ArvPuanIntegration()
    
    if args.command == "start":
        success = integration.start_arvpuan_session(
            session_name=args.session,
            cookie=args.cookie,
            cards_file=args.cards_file,
            proxy=args.proxy
        )
        
        if success:
            print(f"Session {args.session} started successfully")
        else:
            print(f"Failed to start session {args.session}")
            sys.exit(1)
            
    elif args.command == "stop":
        success = integration.stop_arvpuan_session(args.session)
        
        if success:
            print(f"Session {args.session} stopped")
        else:
            print(f"Failed to stop session {args.session}")
            sys.exit(1)
            
    elif args.command == "status":
        status = integration.get_session_status(args.session)
        print(json.dumps(status, indent=2))
        
    elif args.command == "batch":
        # Kartları dosyadan oku
        with open(args.cards_file, 'r') as f:
            cards = [line.strip() for line in f if line.strip()]
        
        success = integration.batch_check_cards(
            session_name=args.session,
            cards=cards,
            cookie=args.cookie,
            proxy=args.proxy
        )
        
        if success:
            print(f"Batch check started for session {args.session}")
            print(f"Total cards: {len(cards)}")
        else:
            print(f"Failed to start batch check")
            sys.exit(1)
            
    elif args.command == "export":
        output_file = integration.export_results(args.session, args.type)
        
        if output_file:
            print(f"Results exported to {output_file}")
        else:
            print(f"Failed to export results")
            sys.exit(1)
            
    elif args.command == "stats":
        stats = integration.get_statistics()
        print(json.dumps(stats, indent=2))
        
    elif args.command == "monitor":
        print("Monitoring sessions... Press Ctrl+C to stop")
        
        def status_callback(session_name, is_active):
            status = "active" if is_active else "inactive"
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Session {session_name}: {status}")
        
        try:
            while True:
                integration.monitor_sessions(status_callback)
                time.sleep(10)
        except KeyboardInterrupt:
            print("\nMonitoring stopped")
            
    else:
        parser.print_help()
        sys.exit(1)

if __name__ == "__main__":
    main()