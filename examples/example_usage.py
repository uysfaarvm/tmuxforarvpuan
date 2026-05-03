#!/usr/bin/env python3
"""
Example usage of Tmux Remote Control Tool for ArvPuan
"""

import json
import time
from datetime import datetime
import subprocess
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from remote_control import TmuxManager
from arvpuan_integration import ArvPuanIntegration

def example_basic_usage():
    """Temel kullanım örneği"""
    print("=== Temel Tmux Kullanımı ===")
    
    # Tmux manager oluştur
    tmux = TmuxManager()
    
    # 1. Yeni oturum başlat
    print("\n1. Yeni oturum başlatılıyor...")
    success = tmux.start_session("test_session", "echo 'Hello from tmux'")
    if success:
        print("✓ Oturum başlatıldı")
    else:
        print("✗ Oturum başlatılamadı")
    
    # 2. Aktif oturumları listele
    print("\n2. Aktif oturumlar:")
    sessions = tmux.list_sessions()
    for session in sessions:
        print(f"  - {session}")
    
    # 3. Oturumda komut çalıştır
    print("\n3. Oturumda komut çalıştırılıyor...")
    success, message = tmux.exec_command("test_session", "ls -la")
    if success:
        print(f"✓ Komut çalıştırıldı: {message}")
    else:
        print(f"✗ Komut çalıştırılamadı: {message}")
    
    # 4. Logları görüntüle
    print("\n4. Oturum logları:")
    logs = tmux.get_session_logs("test_session", lines=10)
    if logs:
        print(logs)
    else:
        print("Log bulunamadı")
    
    # 5. Oturumu durdur
    print("\n5. Oturum durduruluyor...")
    success = tmux.stop_session("test_session")
    if success:
        print("✓ Oturum durduruldu")
    else:
        print("✗ Oturum durdurulamadı")

def example_arvpuan_integration():
    """ArvPuan entegrasyon örneği"""
    print("\n\n=== ArvPuan Entegrasyonu ===")
    
    # ArvPuan integration oluştur
    integration = ArvPuanIntegration()
    
    # Test kartları oluştur
    test_cards = [
        "4111111111111111|01|26|123",
        "5500000000000004|12|27|456",
        "378282246310005|08|28|789"
    ]
    
    # Geçici kart dosyası oluştur
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
        for card in test_cards:
            f.write(card + '\n')
        cards_file = f.name
    
    try:
        # 1. ArvPuan oturumu başlat
        print("\n1. ArvPuan oturumu başlatılıyor...")
        success = integration.start_arvpuan_session(
            session_name="arvpuan_test",
            cookie="test_cookie_here",  # Gerçek cookie ile değiştirin
            cards_file=cards_file
        )
        
        if success:
            print("✓ ArvPuan oturumu başlatıldı")
            
            # 2. Durumu kontrol et
            print("\n2. Oturum durumu kontrol ediliyor...")
            time.sleep(5)  # Başlaması için bekle
            
            status = integration.get_session_status("arvpuan_test")
            print(json.dumps(status, indent=2))
            
            # 3. Logları izle (kısa süre)
            print("\n3. Loglar izleniyor (10 saniye)...")
            for i in range(10):
                logs = integration.export_results("arvpuan_test", "all")
                if logs:
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] Loglar güncellendi")
                time.sleep(1)
            
            # 4. Sonuçları dışa aktar
            print("\n4. Sonuçlar dışa aktarılıyor...")
            output_file = integration.export_results("arvpuan_test", "all")
            if output_file:
                print(f"✓ Sonuçlar kaydedildi: {output_file}")
                
                # Dosya içeriğini göster
                with open(output_file, 'r') as f:
                    print("\nSonuçlar:")
                    print(f.read())
            else:
                print("✗ Sonuçlar dışa aktarılamadı")
            
            # 5. İstatistikleri al
            print("\n5. İstatistikler:")
            stats = integration.get_statistics()
            print(json.dumps(stats, indent=2))
            
            # 6. Oturumu durdur
            print("\n6. Oturum durduruluyor...")
            success = integration.stop_arvpuan_session("arvpuan_test")
            if success:
                print("✓ Oturum durduruldu")
            else:
                print("✗ Oturum durdurulamadı")
                
        else:
            print("✗ ArvPuan oturumu başlatılamadı")
            
    finally:
        # Geçici dosyayı temizle
        os.unlink(cards_file)

def example_api_usage():
    """API kullanım örneği"""
    print("\n\n=== API Kullanımı ===")
    
    # API token (config.yaml'dan alınmalı)
    api_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhcnZwdWFuX3JlbW90ZSIsImlhdCI6MTY4MDAwMDAwMCwiZXhwIjoxNzEwMDAwMDAwfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    
    # API endpoint
    base_url = "http://localhost:8080"
    
    print("API endpoint'leri:")
    print(f"1. Oturum listele: GET {base_url}/api/sessions")
    print(f"2. Komut çalıştır: POST {base_url}/api/exec")
    print(f"3. Oturum başlat: POST {base_url}/api/session/start")
    print(f"4. Oturum durdur: POST {base_url}/api/session/stop")
    print(f"5. Logları al: GET {base_url}/api/session/logs/{{session_name}}")
    print(f"6. Health check: GET {base_url}/api/health")
    
    print("\nÖrnek curl komutları:")
    
    print("\n1. Oturumları listele:")
    print(f'curl -X GET "{base_url}/api/sessions" \\')
    print(f'  -H "Authorization: Bearer {api_token}"')
    
    print("\n2. Komut çalıştır:")
    print(f'curl -X POST "{base_url}/api/exec" \\')
    print(f'  -H "Authorization: Bearer {api_token}" \\')
    print(f'  -H "Content-Type: application/json" \\')
    print(f'  -d \'{{"session": "arvpuan_test", "command": "python checker.py"}}\'')
    
    print("\n3. Yeni oturum başlat:")
    print(f'curl -X POST "{base_url}/api/session/start" \\')
    print(f'  -H "Authorization: Bearer {api_token}" \\')
    print(f'  -H "Content-Type: application/json" \\')
    print(f'  -d \'{{"session_name": "arvpuan_new", "command": "python -m arvpuanv1.runner"}}\'')
    
    print("\n4. Logları al:")
    print(f'curl -X GET "{base_url}/api/session/logs/arvpuan_test?lines=50" \\')
    print(f'  -H "Authorization: Bearer {api_token}"')

def example_cli_usage():
    """CLI kullanım örneği"""
    print("\n\n=== CLI Kullanımı ===")
    
    print("Temel komutlar:")
    print("\n1. Yeni oturum başlat:")
    print("   python remote_control.py start --session arvpuan --command \"python checker.py\"")
    
    print("\n2. Oturuma bağlan:")
    print("   python remote_control.py attach --session arvpuan")
    
    print("\n3. Oturumda komut çalıştır:")
    print("   python remote_control.py exec --session arvpuan --command \"ls -la\"")
    
    print("\n4. Oturumları listele:")
    print("   python remote_control.py list")
    
    print("\n5. Oturumu durdur:")
    print("   python remote_control.py stop --session arvpuan")
    
    print("\n6. Logları görüntüle:")
    print("   python remote_control.py logs --session arvpuan --lines 100 --follow")
    
    print("\n7. Sunucu başlat:")
    print("   python remote_control.py server --host 0.0.0.0 --port 8080")
    
    print("\n8. Durum kontrolü:")
    print("   python remote_control.py status --session arvpuan")
    
    print("\nArvPuan entegrasyon komutları:")
    print("\n1. ArvPuan oturumu başlat:")
    print("   python arvpuan_integration.py start --session arvpuan --cookie YOUR_COOKIE")
    
    print("\n2. Toplu kart kontrolü:")
    print("   python arvpuan_integration.py batch --session arvpuan --cards-file cards.txt --cookie YOUR_COOKIE")
    
    print("\n3. Sonuçları dışa aktar:")
    print("   python arvpuan_integration.py export --session arvpuan --type lives")
    
    print("\n4. İstatistikleri görüntüle:")
    print("   python arvpuan_integration.py stats")
    
    print("\n5. Oturumları izle:")
    print("   python arvpuan_integration.py monitor")

def example_security():
    """Güvenlik örneği"""
    print("\n\n=== Güvenlik Önlemleri ===")
    
    print("1. Kimlik Doğrulama:")
    print("   - Tüm API istekleri JWT token ile doğrulanır")
    print("   - Token config.yaml'daki auth_token ile eşleşmelidir")
    
    print("\n2. IP Kısıtlaması:")
    print("   - Sadece allowed_ips listesindeki IP'ler erişebilir")
    print("   - Varsayılan: localhost ve iç ağ IP'leri")
    
    print("\n3. Komut Beyaz Listesi:")
    print("   - Sadece command_whitelist'teki komutlar çalıştırılabilir")
    print("   - Kötü amaçlı komutlar engellenir")
    
    print("\n4. Rate Limiting:")
    print("   - Dakika başına maksimum istek sayısı sınırlıdır")
    print("   - Varsayılan: 100 istek/dakika")
    
    print("\n5. SSL/TLS:")
    print("   - Production ortamında SSL/TLS zorunludur")
    print("   - config.yaml'da ssl.enabled: true yapılmalıdır")
    
    print("\n6. Loglama ve Audit:")
    print("   - Tüm işlemler detaylı loglanır")
    print("   - Loglar /var/log/tmux_remote.log'da saklanır")
    print("   - Log rotasyonu otomatik yapılır")

def main():
    """Ana fonksiyon"""
    print("Tmux Remote Control Tool - Örnek Kullanımlar")
    print("=" * 50)
    
    # Örnekleri çalıştır
    example_basic_usage()
    example_arvpuan_integration()
    example_api_usage()
    example_cli_usage()
    example_security()
    
    print("\n" + "=" * 50)
    print("Örnekler tamamlandı!")
    print("\nDaha fazla bilgi için README.md dosyasına bakın.")

if __name__ == "__main__":
    main()