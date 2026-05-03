#!/bin/bash
# Tmux Remote Control Tool Installation Script

set -e

echo "Tmux Remote Control Tool Kurulumu"
echo "=================================="

# Kök kullanıcı kontrolü
if [ "$EUID" -ne 0 ]; then 
    echo "Lütfen bu script'i root olarak çalıştırın: sudo ./install.sh"
    exit 1
fi

# Sistem bilgileri
OS=$(uname -s)
ARCH=$(uname -m)

echo "Sistem: $OS $ARCH"
echo ""

# Gereksinimleri kontrol et
echo "Gereksinimler kontrol ediliyor..."

# Tmux kontrolü
if ! command -v tmux &> /dev/null; then
    echo "Tmux bulunamadı. Kuruluyor..."
    
    case "$OS" in
        Linux)
            if [ -f /etc/debian_version ]; then
                apt-get update
                apt-get install -y tmux
            elif [ -f /etc/redhat-release ]; then
                yum install -y tmux
            elif [ -f /etc/arch-release ]; then
                pacman -S --noconfirm tmux
            else
                echo "Desteklenmeyen Linux dağıtımı. Lütfen tmux'ı manuel olarak kurun."
                exit 1
            fi
            ;;
        Darwin)
            brew install tmux
            ;;
        *)
            echo "Desteklenmeyen işletim sistemi: $OS"
            exit 1
            ;;
    esac
fi

echo "✓ Tmux kurulu"

# Python kontrolü
if ! command -v python3 &> /dev/null; then
    echo "Python3 bulunamadı. Kuruluyor..."
    
    case "$OS" in
        Linux)
            if [ -f /etc/debian_version ]; then
                apt-get install -y python3 python3-pip python3-venv
            elif [ -f /etc/redhat-release ]; then
                yum install -y python3 python3-pip
            fi
            ;;
        Darwin)
            brew install python3
            ;;
    esac
fi

echo "✓ Python3 kurulu"

# Python bağımlılıklarını kur
echo "Python bağımlılıkları kuruluyor..."

# Sanal ortam oluştur
VENV_DIR="/opt/tmux_remote/venv"
if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv "$VENV_DIR"
fi

# Bağımlılıkları yükle
"$VENV_DIR/bin/pip" install --upgrade pip
"$VENV_DIR/bin/pip" install -r requirements.txt

echo "✓ Python bağımlılıkları kuruldu"

# Dosyaları kopyala
echo "Sistem dosyaları kopyalanıyor..."

INSTALL_DIR="/opt/tmux_remote"
mkdir -p "$INSTALL_DIR"

# Ana dosyaları kopyala
cp remote_control.py "$INSTALL_DIR/"
cp config.yaml "$INSTALL_DIR/"
cp requirements.txt "$INSTALL_DIR/"

# Log dizini oluştur
mkdir -p /var/log/tmux_remote
chmod 755 /var/log/tmux_remote

# Yapılandırma dosyasını kopyala
if [ ! -f /etc/tmux_remote/config.yaml ]; then
    mkdir -p /etc/tmux_remote
    cp config.yaml /etc/tmux_remote/
    chmod 600 /etc/tmux_remote/config.yaml
fi

# Systemd servisi oluştur
echo "Systemd servisi oluşturuluyor..."

SERVICE_FILE="/etc/systemd/system/tmux-remote.service"
cat > "$SERVICE_FILE" << EOF
[Unit]
Description=Tmux Remote Control Service
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=$INSTALL_DIR
Environment="PATH=$VENV_DIR/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
ExecStart=$VENV_DIR/bin/python $INSTALL_DIR/remote_control.py server --host 0.0.0.0 --port 8080
Restart=always
RestartSec=10
StandardOutput=syslog
StandardError=syslog
SyslogIdentifier=tmux-remote

# Güvenlik
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/log/tmux_remote

[Install]
WantedBy=multi-user.target
EOF

echo "✓ Systemd servisi oluşturuldu"

# Logrotate konfigürasyonu
echo "Logrotate konfigürasyonu oluşturuluyor..."

LOGROTATE_FILE="/etc/logrotate.d/tmux-remote"
cat > "$LOGROTATE_FILE" << EOF
/var/log/tmux_remote/*.log {
    daily
    missingok
    rotate 7
    compress
    delaycompress
    notifempty
    create 640 root adm
    sharedscripts
    postrotate
        systemctl reload tmux-remote.service > /dev/null 2>&1 || true
    endscript
}
EOF

echo "✓ Logrotate konfigürasyonu oluşturuldu"

# Güvenlik duvarı kuralı
echo "Güvenlik duvarı kuralları ekleniyor..."

case "$OS" in
    Linux)
        # UFW kontrolü
        if command -v ufw &> /dev/null && ufw status | grep -q "Status: active"; then
            ufw allow 8080/tcp
            echo "✓ UFW kuralı eklendi"
        fi
        
        # Firewalld kontrolü
        if command -v firewall-cmd &> /dev/null && systemctl is-active --quiet firewalld; then
            firewall-cmd --permanent --add-port=8080/tcp
            firewall-cmd --reload
            echo "✓ Firewalld kuralı eklendi"
        fi
        ;;
esac

# Kullanıcı grupları
echo "Kullanıcı grupları yapılandırılıyor..."

# Tmux grubu oluştur
if ! getent group tmux-remote > /dev/null; then
    groupadd tmux-remote
fi

# Servisi başlat
echo "Servis başlatılıyor..."

systemctl daemon-reload
systemctl enable tmux-remote.service
systemctl start tmux-remote.service

# Servis durumunu kontrol et
if systemctl is-active --quiet tmux-remote.service; then
    echo "✓ Tmux Remote Control servisi başlatıldı"
else
    echo "⚠ Servis başlatılamadı. Lütfen kontrol edin:"
    echo "  systemctl status tmux-remote.service"
    echo "  journalctl -u tmux-remote.service"
fi

# Kurulum tamamlandı
echo ""
echo "=================================="
echo "Kurulum Tamamlandı!"
echo ""
echo "Önemli Bilgiler:"
echo "----------------"
echo "1. Servis Durumu: systemctl status tmux-remote.service"
echo "2. Logları Görüntüle: journalctl -u tmux-remote.service -f"
echo "3. Web Arayüzü: http://localhost:8080"
echo "4. API Token: config.yaml dosyasındaki auth_token"
echo ""
echo "Kullanım Örnekleri:"
echo "-------------------"
echo "# Yeni oturum başlat:"
echo "  $VENV_DIR/bin/python $INSTALL_DIR/remote_control.py start --session arvpuan"
echo ""
echo "# Oturuma komut gönder:"
echo "  $VENV_DIR/bin/python $INSTALL_DIR/remote_control.py exec --session arvpuan --command \"python checker.py\""
echo ""
echo "# Oturum loglarını görüntüle:"
echo "  $VENV_DIR/bin/python $INSTALL_DIR/remote_control.py logs --session arvpuan --lines 50"
echo ""
echo "# API kullanımı:"
echo "  curl -X POST http://localhost:8080/api/exec \\"
echo "    -H \"Authorization: Bearer YOUR_TOKEN\" \\"
echo "    -H \"Content-Type: application/json\" \\"
echo "    -d '{\"session\": \"arvpuan\", \"command\": \"python checker.py\"}'"
echo ""
echo "Güvenlik Notları:"
echo "-----------------"
echo "1. Varsayılan auth_token'ı değiştirin"
echo "2. allowed_ips listesini güncelleyin"
echo "3. SSL/TLS etkinleştirin (production için)"
echo "4. Düzenli yedekleme yapın"
echo ""
echo "Sorun Giderme:"
echo "--------------"
echo "1. Servis çalışmıyorsa: systemctl restart tmux-remote.service"
echo "2. Logları kontrol et: tail -f /var/log/tmux_remote/tmux_remote.log"
echo "3. Port çakışması: netstat -tulpn | grep :8080"
echo "4. Python hataları: $VENV_DIR/bin/python --version"
echo ""
echo "Daha fazla bilgi için README.md dosyasına bakın."