# KMS School Portal — Android Mobile App (Flutter)

A separate, lightweight Android Flutter companion app for the **Kohisar Model School & College (KMS) Django School Management System** over your local Wi-Fi LAN.

## Features
- **Full School Software Access**: Uses an in-app Android WebView to access every feature of KMS (Dashboard, Students, Teachers, Fees, Exams, OMR Studio, Attendance, Reports).
- **Direct Mobile Camera & Gallery Photo Uploads**: Native Android camera & file picker wired to all HTML file inputs — especially the **Mobile Photo Studio (`/mobile-photos/`)** for capturing Student, Teacher, and School photos and saving them directly into the PC's KMS software & PostgreSQL database.
- **Auto-Find School PC on Wi-Fi**: One-tap Wi-Fi LAN scanner that automatically locates the School PC running KMS on port `8000`.
- **QR Camera Support**: Grants camera permission for Student & Teacher QR Attendance Scanner screens inside the app.

## Installing on Android Phone
1. Ensure the School PC and Android phone are on the **same Wi-Fi network**.
2. Start KMS on the School PC using `kms_run.bat` (and run `kms_allow_mobile_firewall.bat` once as Administrator if blocked by Windows Firewall).
3. Either copy `release/KMS_Mobile_App.apk` to the phone, OR open `/mobile-connect/` on the PC and scan the **APK Download QR code** from the Android phone.
4. Open **KMS School Portal** on the phone, tap **Auto-Find School PC on Wi-Fi** (or enter the PC's Wi-Fi IP like `http://192.168.100.7:8000`), and log in!

## Rebuilding APK from Source
```bash
cd kms_mobile_app
flutter pub get
flutter build apk --release
```
The release APK is generated at `build/app/outputs/flutter-apk/app-release.apk`.
