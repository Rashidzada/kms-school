import 'package:material_ui/material_ui.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import 'package:permission_handler/permission_handler.dart';

import '../services/lan_discovery_service.dart';

class QrServerScanScreen extends StatefulWidget {
  const QrServerScanScreen({super.key});

  @override
  State<QrServerScanScreen> createState() => _QrServerScanScreenState();
}

class _QrServerScanScreenState extends State<QrServerScanScreen> {
  final MobileScannerController _scannerController = MobileScannerController(
    detectionSpeed: DetectionSpeed.noDuplicates,
    formats: const <BarcodeFormat>[BarcodeFormat.qrCode],
  );

  bool _handled = false;
  bool _torchOn = false;
  bool _permissionGranted = false;
  bool _checkingPermission = true;
  String? _scanHint;

  @override
  void initState() {
    super.initState();
    _ensureCameraPermission();
  }

  Future<void> _ensureCameraPermission() async {
    final status = await Permission.camera.request();
    if (!mounted) return;
    setState(() {
      _permissionGranted = status.isGranted;
      _checkingPermission = false;
    });
  }

  @override
  void dispose() {
    _scannerController.dispose();
    super.dispose();
  }

  void _onDetect(BarcodeCapture capture) {
    if (_handled) return;
    for (final barcode in capture.barcodes) {
      final raw = barcode.rawValue?.trim() ?? '';
      if (raw.isEmpty) continue;

      final normalized = LanDiscoveryService.normalizeBaseUrl(raw);
      final uri = Uri.tryParse(normalized);
      if (uri != null &&
          (uri.scheme == 'http' || uri.scheme == 'https') &&
          uri.host.isNotEmpty) {
        _handled = true;
        Navigator.of(context).pop(normalized);
        return;
      } else {
        setState(() {
          _scanHint =
              'Scanned QR is not a School PC Wi-Fi URL. Please scan the QR code on Mobile Wi-Fi App (LAN).';
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(
        title: const Text('Scan PC QR Code'),
        backgroundColor: const Color(0xFF1A365D),
        foregroundColor: Colors.white,
        actions: [
          if (_permissionGranted)
            IconButton(
              tooltip: 'Toggle Flashlight',
              icon: Icon(
                _torchOn ? Icons.flash_on_rounded : Icons.flash_off_rounded,
              ),
              onPressed: () async {
                await _scannerController.toggleTorch();
                if (!mounted) return;
                setState(() {
                  _torchOn = !_torchOn;
                });
              },
            ),
        ],
      ),
      body: _checkingPermission
          ? const Center(
              child: CircularProgressIndicator(color: Colors.white),
            )
          : !_permissionGranted
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(24),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(
                          Icons.camera_alt_outlined,
                          size: 64,
                          color: Colors.white70,
                        ),
                        const SizedBox(height: 16),
                        const Text(
                          'Camera Permission Required',
                          style: TextStyle(
                            color: Colors.white,
                            fontSize: 18,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        const SizedBox(height: 8),
                        const Text(
                          'Allow camera access so the app can scan the QR code displayed on the School PC.',
                          textAlign: TextAlign.center,
                          style: TextStyle(color: Colors.white70, fontSize: 13.5),
                        ),
                        const SizedBox(height: 20),
                        ElevatedButton.icon(
                          onPressed: _ensureCameraPermission,
                          icon: const Icon(Icons.refresh_rounded),
                          label: const Text('Grant Camera Permission'),
                        ),
                      ],
                    ),
                  ),
                )
              : Stack(
                  fit: StackFit.expand,
                  children: [
                    MobileScanner(
                      controller: _scannerController,
                      onDetect: _onDetect,
                    ),
                    // Center scanning guide box
                    Center(
                      child: Container(
                        width: 250,
                        height: 250,
                        decoration: BoxDecoration(
                          border: Border.all(
                            color: const Color(0xFF38BDF8),
                            width: 3,
                          ),
                          borderRadius: BorderRadius.circular(20),
                        ),
                      ),
                    ),
                    // Bottom instruction pill
                    Positioned(
                      left: 20,
                      right: 20,
                      bottom: 32,
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 16,
                          vertical: 14,
                        ),
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.78),
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(
                            color: Colors.white.withValues(alpha: 0.2),
                          ),
                        ),
                        child: Text(
                          _scanHint ??
                              'Point camera at the QR code on the School PC\n(Sidebar → Mobile Wi-Fi App / LAN)',
                          textAlign: TextAlign.center,
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 13.5,
                            fontWeight: FontWeight.w600,
                            height: 1.4,
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
    );
  }
}
