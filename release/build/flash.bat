@echo off
REM Realme C53 (RMX3760) — Flash KernelSU Boot Image (Android 13 / 5.4.254)
REM Jalankan dari folder hasil ekstrak release

echo ============================================
echo Realme C53 A13 KernelSU Flash Tool
echo ============================================
echo.

adb get-state >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Perangkat tidak terdeteksi ADB. Aktifkan USB debugging lalu sambungkan kabel.
    pause
    exit /b 1
)

echo [1/4] Reboot ke bootloader (fastboot)...
adb reboot bootloader
ping -n 6 127.0.0.1 >nul

echo [2/4] Test boot sementara (fastboot boot)...
fastboot boot kernelsu_patched_boot.img
echo.
echo Cek di HP setelah menyala:
echo - Layar, touch, WiFi, sinyal normal?
echo - KernelSU-Next Manager mendeteksi Working?
echo Jika YA: Tekan tombol apa saja untuk flash permanen ke boot_a & boot_b.
echo Jika TIDAK: Tutup jendela ini lalu reboot paksa HP (HP kembali ke boot stok).
pause

echo [3/4] Flashing ke kedua slot (boot_a & boot_b)...
fastboot flash boot_a kernelsu_patched_boot.img
fastboot flash boot_b kernelsu_patched_boot.img

echo [4/4] Reboot...
fastboot reboot

echo.
echo Selesai! Install APK Manager jika belum terpasang:
echo   adb install apk\KernelSU_Next.apk
pause
