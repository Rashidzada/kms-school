# School Management System (SMS) — Android Mobile App (Flutter)

A general-purpose, standalone Android Flutter companion app for the **Django School Management System** over your local Wi-Fi LAN. Works for **any school** running this software — the app automatically displays the connected school's name and features once connected.

## Features
- **Full School Software Access**: In-app Android WebView giving full access to every feature (Dashboard, Students, Teachers, Fees, Exams, OMR Studio, Attendance, Reports) with Back/Forward/Reload controls.
- **Direct Mobile Camera & Gallery Photo Uploads**: Native Android camera & file picker wired to all HTML file inputs — especially the **Mobile Photo Studio (`/mobile-photos/`)** for capturing Student, Teacher, and School photos and saving them directly into the PC's software & PostgreSQL database.
- **1-Tap QR Code Connect**: Tap **Scan QR Code from PC Web** to scan the exact same QR code shown on `/mobile-connect/` and connect in 1 second.
- **Auto-Find School PC on Wi-Fi**: One-tap Wi-Fi LAN scanner that automatically locates the School PC running on port `8000`.
- **QR Camera Support**: Grants camera permission for Student & Teacher QR Attendance Scanner screens inside the app.

## Installing on Android Phone
1. Ensure the School PC and Android phone are on the **same Wi-Fi network**.
2. Start the server on the School PC using `kms_run.bat` (and run `kms_allow_mobile_firewall.bat` once as Administrator if blocked by Windows Firewall).
3. Either copy `release/School_Management_SMS.apk` to the phone, OR open `/mobile-connect/` on the PC and scan the **APK Download QR code** from the Android phone.
4. Open **School Management SMS** on the phone, tap **Auto-Find School PC on Wi-Fi** (or enter the PC's Wi-Fi IP like `http://192.168.100.7:8000`), and log in!

## Rebuilding APK from Source
```bash
cd kms_mobile_app
flutter pub get
flutter build apk --release
```
The release APK is generated at `build/app/outputs/flutter-apk/app-release.apk`.
