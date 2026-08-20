#!/bin/bash

PLIST_NAME="com.lingg.desktopticker"
PLIST_PATH="$HOME/Library/LaunchAgents/${PLIST_NAME}.plist"
USER_ID=$(id -u)
SERVICE_TARGET="gui/${USER_ID}"
SERVICE_ID="${SERVICE_TARGET}/${PLIST_NAME}"

is_loaded() {
    launchctl print "$SERVICE_ID" >/dev/null 2>&1
}

stop_service() {
    launchctl bootout "$SERVICE_TARGET" "$PLIST_PATH" >/dev/null 2>&1 || true
    launchctl bootout "$SERVICE_ID" >/dev/null 2>&1 || true
    launchctl unload "$PLIST_PATH" >/dev/null 2>&1 || true
}

case "$1" in
    start)
        echo "启动 DesktopTicker 自动启动..."
        if [ -f "$PLIST_PATH" ]; then
            stop_service
            launchctl enable "$SERVICE_ID" >/dev/null 2>&1 || true
            if launchctl bootstrap "$SERVICE_TARGET" "$PLIST_PATH" >/dev/null 2>&1 || launchctl load "$PLIST_PATH" >/dev/null 2>&1; then
                launchctl kickstart -k "$SERVICE_ID" >/dev/null 2>&1 || true
                sleep 1
                if is_loaded; then
                    echo "✓ 已启动"
                else
                    echo "✗ 已尝试启动，但服务未成功加载"
                    exit 1
                fi
            else
                echo "✗ 启动失败"
                exit 1
            fi
        else
            echo "✗ Plist 文件不存在，请先运行 setup_autostart.py"
            exit 1
        fi
        ;;
    stop)
        echo "停止 DesktopTicker 自动启动..."
        stop_service
        if is_loaded; then
            echo "✗ 停止失败"
            exit 1
        else
            echo "✓ 已停止"
        fi
        ;;
    restart)
        echo "重启 DesktopTicker 自动启动..."
        stop_service
        if launchctl bootstrap "$SERVICE_TARGET" "$PLIST_PATH" >/dev/null 2>&1 || launchctl load "$PLIST_PATH" >/dev/null 2>&1; then
            launchctl kickstart -k "$SERVICE_ID" >/dev/null 2>&1 || true
            sleep 1
            if is_loaded; then
                echo "✓ 已重启"
            else
                echo "✗ 已尝试重启，但服务未成功加载"
                exit 1
            fi
        else
            echo "✗ 重启失败"
            exit 1
        fi
        ;;
    status)
        echo "检查 DesktopTicker 自动启动状态..."
        if is_loaded; then
            echo "✓ 服务正在运行"
        else
            echo "✗ 服务未运行"
            exit 1
        fi
        ;;
    *)
        echo "用法: $0 {start|stop|restart|status}"
        echo ""
        echo "  start   - 启用开机自动启动"
        echo "  stop    - 禁用开机自动启动"
        echo "  restart - 重启自动启动服务"
        echo "  status  - 查看当前状态"
        exit 1
        ;;
esac
