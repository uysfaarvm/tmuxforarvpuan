# Tmux Remote Control Tool for ArvPuan

Bu araç, tmux kullanarak uzaktan kontrol ve arka plan erişimi sağlar. Kullanıcı ile aynı yetkide çalışır ve arvPuan sistemiyle uyumludur.

## Özellikler

- **Tmux Tabanlı Oturum Yönetimi**: Her kullanıcı için izole tmux oturumları
- **Arka Plan Erişimi**: Süreçler arka planda çalışmaya devam eder
- **Uzaktan Kontrol**: SSH veya WebSocket üzerinden kontrol imkanı
- **Güvenlik**: Kullanıcı izinleriyle sınırlı erişim
- **Log Kaydı**: Tüm işlemler detaylı loglanır

## Kurulum

### Gereksinimler
- Python 3.8+
- tmux 3.0+
- Linux/Unix sistemi

### Kurulum Adımları

```bash
# Repoyu klonla
git clone https://github.com/uysfaarvm/tmuxforarvpuan.git
cd tmuxforarvpuan

# Gerekli bağımlılıkları yükle
pip install -r requirements.txt

# Aracı kur
chmod +x install.sh
sudo ./install.sh
```

## Kullanım

### Temel Kullanım

```bash
# Yeni bir tmux oturumu başlat
python remote_control.py start --session arvpuan_session

# Oturuma bağlan
python remote_control.py attach --session arvpuan_session

# Arka planda komut çalıştır
python remote_control.py exec --session arvpuan_session --command "python arvpuan_checker.py"

# Oturumları listele
python remote_control.py list

# Oturumu durdur
python remote_control.py stop --session arvpuan_session
```

### ArvPuan Entegrasyonu

```bash
# ArvPuan kontrolcüsünü arka planda çalıştır
python remote_control.py exec --session arvpuan \
  --command "python -m arvpuanv1.runner --cookie YOUR_COOKIE --cards cards.txt"

# Logları izle
python remote_control.py logs --session arvpuan --follow

# Durumu kontrol et
python remote_control.py status --session arvpuan
```

### Uzaktan Erişim

```bash
# WebSocket sunucusunu başlat
python remote_control.py server --port 8080 --auth-token YOUR_SECRET_TOKEN

# Uzaktan komut gönder
curl -X POST http://localhost:8080/exec \
  -H "Authorization: Bearer YOUR_SECRET_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"session": "arvpuan", "command": "python checker.py"}'
```

## Güvenlik

- Tüm bağlantılar TLS ile şifrelenir
- JWT tabanlı kimlik doğrulama
- Komut beyaz listesi
- Rate limiting
- Tüm işlemler audit log'da kaydedilir

## Yapılandırma

`config.yaml` dosyasını düzenleyerek ayarları özelleştirebilirsiniz:

```yaml
security:
  auth_token: "your-secret-token-here"
  allowed_ips:
    - "192.168.1.0/24"
    - "10.0.0.0/8"
  
tmux:
  session_prefix: "arvpuan_"
  default_shell: "/bin/bash"
  
logging:
  level: "INFO"
  file: "/var/log/tmux_remote.log"
  
server:
  host: "0.0.0.0"
  port: 8080
  ssl_enabled: true
  ssl_cert: "/path/to/cert.pem"
  ssl_key: "/path/to/key.pem"
```

## Sistem Servisi Olarak Çalıştırma

```bash
# Systemd servisi oluştur
sudo cp tmux-remote.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable tmux-remote.service
sudo systemctl start tmux-remote.service

# Durumu kontrol et
sudo systemctl status tmux-remote.service
```

## Sorun Giderme

### Tmux Bulunamadı
```bash
sudo apt-get install tmux  # Debian/Ubuntu
sudo yum install tmux      # CentOS/RHEL
```

### İzin Sorunları
```bash
# Kullanıcıyı tmux grubuna ekle
sudo usermod -a -G tmux $USER
```

### Bağlantı Sorunları
```bash
# Güvenlik duvarı portunu aç
sudo ufw allow 8080/tcp
```

## Katkıda Bulunma

1. Fork yapın
2. Feature branch oluşturun (`git checkout -b feature/amazing-feature`)
3. Değişikliklerinizi commit edin (`git commit -m 'Add amazing feature'`)
4. Branch'inizi push edin (`git push origin feature/amazing-feature`)
5. Pull Request açın

## Lisans

Bu proje MIT lisansı altında lisanslanmıştır. Detaylar için LICENSE dosyasına bakın.

## Destek

Sorularınız için:
- GitHub Issues: https://github.com/uysfaarvm/tmuxforarvpuan/issues
- Email: support@example.com