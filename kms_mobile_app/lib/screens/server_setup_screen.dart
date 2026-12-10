import 'package:material_ui/material_ui.dart';

import '../services/lan_discovery_service.dart';
import 'portal_webview_screen.dart';
import 'qr_server_scan_screen.dart';

class ServerSetupScreen extends StatefulWidget {
  final String? initialUrl;
  final bool allowBack;

  const ServerSetupScreen({
    super.key,
    this.initialUrl,
    this.allowBack = false,
  });

  @override
  State<ServerSetupScreen> createState() => _ServerSetupScreenState();
}

class _ServerSetupScreenState extends State<ServerSetupScreen> {
  late final TextEditingController _urlController;
  bool _isTesting = false;
  bool _isScanning = false;
  String? _statusMessage;
  bool _isError = false;

  @override
  void initState() {
    super.initState();
    _urlController = TextEditingController(
      text: widget.initialUrl?.isNotEmpty == true
          ? widget.initialUrl
          : LanDiscoveryService.defaultServerHint,
    );
  }

  @override
  void dispose() {
    _urlController.dispose();
    super.dispose();
  }

  Future<void> _connectToServer() async {
    final normalized = LanDiscoveryService.normalizeBaseUrl(_urlController.text);
    if (normalized.isEmpty) {
      setState(() {
        _isError = true;
        _statusMessage = 'Please enter the School PC Wi-Fi address (e.g. 192.168.100.7:8000).';
      });
      return;
    }

    setState(() {
      _isTesting = true;
      _isError = false;
      _statusMessage = 'Testing connection to $normalized ...';
    });

    final info = await LanDiscoveryService.pingServer(
      normalized,
      timeout: const Duration(seconds: 4),
    );

    if (!mounted) return;

    if (info != null) {
      await LanDiscoveryService.saveServer(info);
      setState(() {
        _isTesting = false;
        _isError = false;
        _statusMessage = 'Connected to ${info.schoolName}! Opening portal...';
      });
      _openPortal(info.url, info.schoolName);
    } else {
      setState(() {
        _isTesting = false;
        _isError = true;
        _statusMessage =
            'Could not reach $normalized.\nMake sure both PC and phone are on the same Wi-Fi, kms_run.bat is running, and Windows Firewall allows port 8000.';
      });
    }
  }

  Future<void> _scanQrCode() async {
    final scannedUrl = await Navigator.of(context).push<String>(
      MaterialPageRoute(
        builder: (_) => const QrServerScanScreen(),
      ),
    );
    if (!mounted || scannedUrl == null || scannedUrl.isEmpty) return;
    _urlController.text = scannedUrl;
    await _connectToServer();
  }

  Future<void> _openAnyway() async {
    final normalized = LanDiscoveryService.normalizeBaseUrl(_urlController.text);
    if (normalized.isEmpty) return;
    await LanDiscoveryService.saveServerUrlOnly(normalized);
    if (!mounted) return;
    _openPortal(normalized, 'School Management System (SMS)');
  }

  Future<void> _autoFindServer() async {
    setState(() {
      _isScanning = true;
      _isError = false;
      _statusMessage = 'Searching your Wi-Fi network for the School PC...';
    });

    final found = await LanDiscoveryService.discoverSchoolServer(
      port: 8000,
      onProgress: (msg) {
        if (!mounted) return;
        setState(() {
          _statusMessage = msg;
        });
      },
    );

    if (!mounted) return;

    if (found != null) {
      _urlController.text = found.url;
      await LanDiscoveryService.saveServer(found);
      setState(() {
        _isScanning = false;
        _isError = false;
        _statusMessage = 'Found ${found.schoolName} at ${found.url}!';
      });
      await Future<void>.delayed(const Duration(milliseconds: 500));
      if (!mounted) return;
      _openPortal(found.url, found.schoolName);
    } else {
      setState(() {
        _isScanning = false;
        _isError = true;
        _statusMessage =
            'No School PC found automatically on Wi-Fi port 8000.\nCheck the Wi-Fi IP shown on the PC (kms_run.bat) and enter it manually above.';
      });
    }
  }

  void _openPortal(String url, String schoolName) {
    Navigator.of(context).pushAndRemoveUntil(
      MaterialPageRoute(
        builder: (_) => PortalWebViewScreen(
          baseUrl: url,
          schoolName: schoolName,
        ),
      ),
      (route) => false,
    );
  }

  @override
  Widget build(BuildContext context) {
    final busy = _isTesting || _isScanning;

    return Scaffold(
      backgroundColor: const Color(0xFFF1F5F9),
      appBar: widget.allowBack
          ? AppBar(
              title: const Text('School Wi-Fi Server Setup'),
              backgroundColor: const Color(0xFF1A365D),
              foregroundColor: Colors.white,
            )
          : null,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 460),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  // Branded Header Card
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 20,
                      vertical: 26,
                    ),
                    decoration: BoxDecoration(
                      gradient: const LinearGradient(
                        colors: [Color(0xFF1A365D), Color(0xFF2B6CB0)],
                        begin: Alignment.topLeft,
                        end: Alignment.bottomRight,
                      ),
                      borderRadius: BorderRadius.circular(20),
                      boxShadow: [
                        BoxShadow(
                          color: const Color(0xFF1A365D).withValues(alpha: 0.25),
                          blurRadius: 16,
                          offset: const Offset(0, 6),
                        ),
                      ],
                    ),
                    child: Column(
                      children: [
                        Container(
                          width: 84,
                          height: 84,
                          decoration: BoxDecoration(
                            borderRadius: BorderRadius.circular(20),
                            boxShadow: [
                              BoxShadow(
                                color: Colors.black.withValues(alpha: 0.25),
                                blurRadius: 12,
                                offset: const Offset(0, 4),
                              ),
                            ],
                          ),
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(20),
                            child: Image.asset(
                              'assets/images/sms_logo.png',
                              fit: BoxFit.cover,
                            ),
                          ),
                        ),
                        const SizedBox(height: 14),
                        const Text(
                          'School Management System',
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            color: Colors.white,
                            fontSize: 21,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 10,
                            vertical: 3,
                          ),
                          decoration: BoxDecoration(
                            color: Colors.white.withValues(alpha: 0.16),
                            borderRadius: BorderRadius.circular(20),
                          ),
                          child: const Text(
                            'SMS MOBILE PORTAL',
                            style: TextStyle(
                              color: Colors.white,
                              fontSize: 11,
                              fontWeight: FontWeight.w700,
                              letterSpacing: 1.1,
                            ),
                          ),
                        ),
                        const SizedBox(height: 8),
                        Text(
                          'Connect over Wi-Fi LAN for full software access & instant Student / Teacher camera photo uploads',
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            color: Colors.white.withValues(alpha: 0.88),
                            fontSize: 13,
                            height: 1.35,
                          ),
                        ),
                      ],
                    ),
                  ),

                  const SizedBox(height: 20),

                  // Server Input Card
                  Card(
                    elevation: 2,
                    color: Colors.white,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(18),
                    ),
                    child: Padding(
                      padding: const EdgeInsets.all(20),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          const Text(
                            'School Computer Wi-Fi Address',
                            style: TextStyle(
                              fontWeight: FontWeight.w700,
                              fontSize: 15,
                              color: Color(0xFF1E293B),
                            ),
                          ),
                          const SizedBox(height: 6),
                          const Text(
                            'Enter the Wi-Fi IP shown when your School Management software runs on the PC (e.g. http://192.168.100.7:8000)',
                            style: TextStyle(
                              fontSize: 12.5,
                              color: Color(0xFF64748B),
                            ),
                          ),
                          const SizedBox(height: 14),
                          TextField(
                            controller: _urlController,
                            enabled: !busy,
                            keyboardType: TextInputType.url,
                            autocorrect: false,
                            decoration: InputDecoration(
                              labelText: 'Server URL or IP:Port',
                              hintText: 'http://192.168.100.7:8000',
                              prefixIcon: const Icon(Icons.wifi_rounded),
                              border: OutlineInputBorder(
                                borderRadius: BorderRadius.circular(12),
                              ),
                              filled: true,
                              fillColor: const Color(0xFFF8FAFC),
                            ),
                            onSubmitted: (_) => _connectToServer(),
                          ),
                          const SizedBox(height: 16),

                          // 1-Tap QR Scan Button (scans the exact same QR code shown on /mobile-connect/)
                          ElevatedButton.icon(
                            onPressed: busy ? null : _scanQrCode,
                            style: ElevatedButton.styleFrom(
                              backgroundColor: const Color(0xFF0F766E),
                              foregroundColor: Colors.white,
                              padding: const EdgeInsets.symmetric(vertical: 14),
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(12),
                              ),
                            ),
                            icon: const Icon(Icons.qr_code_scanner_rounded),
                            label: const Text(
                              'Scan QR Code from PC Web',
                              style: TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),

                          const SizedBox(height: 10),

                          // Primary Connect Button
                          ElevatedButton.icon(
                            onPressed: busy ? null : _connectToServer,
                            style: ElevatedButton.styleFrom(
                              backgroundColor: const Color(0xFF1A365D),
                              foregroundColor: Colors.white,
                              padding: const EdgeInsets.symmetric(vertical: 14),
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(12),
                              ),
                            ),
                            icon: _isTesting
                                ? const SizedBox(
                                    width: 18,
                                    height: 18,
                                    child: CircularProgressIndicator(
                                      strokeWidth: 2.2,
                                      color: Colors.white,
                                    ),
                                  )
                                : const Icon(Icons.login_rounded),
                            label: Text(
                              _isTesting
                                  ? 'Connecting...'
                                  : 'Connect to School Software',
                              style: const TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),

                          const SizedBox(height: 10),

                          // Auto-Discover Button
                          OutlinedButton.icon(
                            onPressed: busy ? null : _autoFindServer,
                            style: OutlinedButton.styleFrom(
                              foregroundColor: const Color(0xFF0F766E),
                              side: const BorderSide(
                                color: Color(0xFF0F766E),
                                width: 1.4,
                              ),
                              padding: const EdgeInsets.symmetric(vertical: 13),
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(12),
                              ),
                            ),
                            icon: _isScanning
                                ? const SizedBox(
                                    width: 18,
                                    height: 18,
                                    child: CircularProgressIndicator(
                                      strokeWidth: 2.2,
                                      color: Color(0xFF0F766E),
                                    ),
                                  )
                                : const Icon(Icons.radar_rounded),
                            label: Text(
                              _isScanning
                                  ? 'Scanning Wi-Fi...'
                                  : 'Auto-Find School PC on Wi-Fi',
                              style: const TextStyle(
                                fontSize: 14.5,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),

                          if (_statusMessage != null) ...[
                            const SizedBox(height: 14),
                            Container(
                              padding: const EdgeInsets.all(12),
                              decoration: BoxDecoration(
                                color: _isError
                                    ? const Color(0xFFFEF2F2)
                                    : const Color(0xFFECFDF5),
                                borderRadius: BorderRadius.circular(10),
                                border: Border.all(
                                  color: _isError
                                      ? const Color(0xFFFCA5A5)
                                      : const Color(0xFF6EE7B7),
                                ),
                              ),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    _statusMessage!,
                                    style: TextStyle(
                                      fontSize: 12.5,
                                      color: _isError
                                          ? const Color(0xFF991B1B)
                                          : const Color(0xFF065F46),
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                                  if (_isError && !busy) ...[
                                    const SizedBox(height: 8),
                                    TextButton.icon(
                                      onPressed: _openAnyway,
                                      icon: const Icon(Icons.open_in_browser, size: 18),
                                      label: const Text('Open Address Anyway'),
                                      style: TextButton.styleFrom(
                                        padding: EdgeInsets.zero,
                                        minimumSize: const Size(0, 30),
                                      ),
                                    ),
                                  ],
                                ],
                              ),
                            ),
                          ],
                        ],
                      ),
                    ),
                  ),

                  const SizedBox(height: 16),

                  // Quick Checklist Card
                  Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(color: const Color(0xFFE2E8F0)),
                    ),
                    child: const Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Icon(Icons.info_outline,
                                size: 18, color: Color(0xFF2B6CB0)),
                            SizedBox(width: 8),
                            Text(
                              'Quick Wi-Fi Checklist',
                              style: TextStyle(
                                fontWeight: FontWeight.w700,
                                fontSize: 13.5,
                                color: Color(0xFF1E293B),
                              ),
                            ),
                          ],
                        ),
                        SizedBox(height: 8),
                        Text(
                          '1. Connect this phone and the School PC to the same Wi-Fi.\n'
                          '2. On the School PC, start KMS via kms_run.bat and open Mobile Wi-Fi App (LAN).\n'
                          '3. Tap "Scan QR Code from PC Web" above and scan the QR code (or tap Auto-Find).\n'
                          '4. If blocked by Windows Firewall, run kms_allow_mobile_firewall.bat once as Administrator on the PC.',
                          style: TextStyle(
                            fontSize: 12.2,
                            color: Color(0xFF475569),
                            height: 1.45,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
