import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';
import 'package:image_picker/image_picker.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:webview_flutter/webview_flutter.dart';
import 'package:webview_flutter_android/webview_flutter_android.dart';

import '../services/lan_discovery_service.dart';
import 'qr_server_scan_screen.dart';
import 'server_setup_screen.dart';

class PortalWebViewScreen extends StatefulWidget {
  final String baseUrl;
  final String schoolName;

  const PortalWebViewScreen({
    super.key,
    required this.baseUrl,
    required this.schoolName,
  });

  @override
  State<PortalWebViewScreen> createState() => _PortalWebViewScreenState();
}

class _PortalWebViewScreenState extends State<PortalWebViewScreen> {
  late final WebViewController _controller;
  final ImagePicker _imagePicker = ImagePicker();

  double _loadProgress = 0;
  String _currentUrl = '';
  bool _hasConnectionError = false;
  String _errorDescription = '';
  int _selectedNavIndex = 0;
  DateTime? _lastBackPressed;

  @override
  void initState() {
    super.initState();
    _currentUrl = widget.baseUrl;
    _initWebView();
  }

  void _initWebView() {
    _controller = WebViewController(
      onPermissionRequest: (WebViewPermissionRequest request) async {
        // Grant camera access for QR attendance scanner pages inside the WebView
        await Permission.camera.request();
        await request.grant();
      },
    )
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(const Color(0xFFF7FAFC))
      ..setNavigationDelegate(
        NavigationDelegate(
          onProgress: (int progress) {
            if (!mounted) return;
            setState(() {
              _loadProgress = progress / 100.0;
            });
          },
          onPageStarted: (String url) {
            if (!mounted) return;
            setState(() {
              _currentUrl = url;
              _hasConnectionError = false;
              _syncBottomNav(url);
            });
          },
          onPageFinished: (String url) {
            if (!mounted) return;
            setState(() {
              _currentUrl = url;
              _loadProgress = 1.0;
              _syncBottomNav(url);
            });
          },
          onWebResourceError: (WebResourceError error) {
            if (error.isForMainFrame != true) return;
            if (!mounted) return;
            setState(() {
              _hasConnectionError = true;
              _errorDescription = error.description;
            });
          },
          onNavigationRequest: (NavigationRequest request) {
            return NavigationDecision.navigate;
          },
        ),
      );

    // Enable Android Camera + Gallery + File Picker for ALL HTML <input type="file"> forms
    final platformController = _controller.platform;
    if (platformController is AndroidWebViewController) {
      platformController.setMediaPlaybackRequiresUserGesture(false);
      platformController.setOnShowFileSelector(_handleAndroidFileChooser);
    }

    _controller.loadRequest(Uri.parse(widget.baseUrl));
  }

  void _syncBottomNav(String url) {
    final uri = Uri.tryParse(url);
    final path = uri?.path ?? '/';
    if (path.startsWith('/mobile-photos')) {
      _selectedNavIndex = 2;
    } else if (path.startsWith('/students')) {
      _selectedNavIndex = 1;
    } else if (path.startsWith('/teachers')) {
      _selectedNavIndex = 3;
    } else {
      _selectedNavIndex = 0;
    }
  }

  /// Native Android file & camera chooser wired to every `<input type="file">` in the web app.
  /// Works seamlessly on Student Add/Edit, Teacher Add/Edit, Mobile Photo Studio, School Logo,
  /// and Excel / Backup file uploads — saving directly into Django & PostgreSQL.
  Future<List<String>> _handleAndroidFileChooser(
    FileSelectorParams params,
  ) async {
    try {
      final acceptsImage = params.acceptTypes.isEmpty ||
          params.acceptTypes.any(
            (t) => t.toLowerCase().contains('image') || t == '*/*',
          );

      // Direct camera capture if the button specified capture="environment" (e.g. "Take Photo")
      if (params.isCaptureEnabled && acceptsImage) {
        return await _pickFromCamera();
      }

      if (!mounted) return [];

      // Otherwise show a clear, touch-friendly picker sheet
      final choice = await showModalBottomSheet<String>(
        context: context,
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
        ),
        builder: (ctx) => SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 20),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 42,
                  height: 4,
                  margin: const EdgeInsets.only(bottom: 14),
                  decoration: BoxDecoration(
                    color: Colors.grey.shade300,
                    borderRadius: BorderRadius.circular(10),
                  ),
                ),
                const Text(
                  'Upload Photo or File',
                  style: TextStyle(
                    fontSize: 16.5,
                    fontWeight: FontWeight.w800,
                    color: Color(0xFF1A365D),
                  ),
                ),
                const SizedBox(height: 14),
                if (acceptsImage) ...[
                  ListTile(
                    leading: const CircleAvatar(
                      backgroundColor: Color(0xFFDBEAFE),
                      child: Icon(Icons.camera_alt_rounded,
                          color: Color(0xFF1D4ED8)),
                    ),
                    title: const Text(
                      'Take Photo with Camera',
                      style: TextStyle(fontWeight: FontWeight.w700),
                    ),
                    subtitle: const Text(
                      'Capture student, teacher, or school photo directly',
                    ),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                    onTap: () => Navigator.pop(ctx, 'camera'),
                  ),
                  const SizedBox(height: 6),
                  ListTile(
                    leading: const CircleAvatar(
                      backgroundColor: Color(0xFFD1FAE5),
                      child: Icon(Icons.photo_library_rounded,
                          color: Color(0xFF047857)),
                    ),
                    title: const Text(
                      'Choose Photo from Gallery',
                      style: TextStyle(fontWeight: FontWeight.w700),
                    ),
                    subtitle: const Text('Pick an existing photo from phone'),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                    onTap: () => Navigator.pop(ctx, 'gallery'),
                  ),
                  const SizedBox(height: 6),
                ],
                ListTile(
                  leading: const CircleAvatar(
                    backgroundColor: Color(0xFFF1F5F9),
                    child: Icon(Icons.folder_open_rounded,
                        color: Color(0xFF334155)),
                  ),
                  title: const Text(
                    'Browse Phone Files',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                  subtitle: const Text('Images, Excel (.xlsx), PDF, or SQL'),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(12),
                  ),
                  onTap: () => Navigator.pop(ctx, 'file'),
                ),
              ],
            ),
          ),
        ),
      );

      if (choice == 'camera') {
        return await _pickFromCamera();
      } else if (choice == 'gallery') {
        return await _pickFromGallery();
      } else if (choice == 'file') {
        return await _pickAnyFile();
      }
      return [];
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('File selection failed: $e')),
        );
      }
      return [];
    }
  }

  Future<List<String>> _pickFromCamera() async {
    final camStatus = await Permission.camera.request();
    if (!camStatus.isGranted) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Camera permission is required to take photos.'),
          ),
        );
      }
      return [];
    }
    final picked = await _imagePicker.pickImage(
      source: ImageSource.camera,
      imageQuality: 88,
      maxWidth: 1600,
      maxHeight: 1600,
    );
    if (picked == null) return [];
    return [File(picked.path).uri.toString()];
  }

  Future<List<String>> _pickFromGallery() async {
    final picked = await _imagePicker.pickImage(
      source: ImageSource.gallery,
      imageQuality: 90,
      maxWidth: 1800,
      maxHeight: 1800,
    );
    if (picked == null) return [];
    return [File(picked.path).uri.toString()];
  }

  Future<List<String>> _pickAnyFile() async {
    final picked = await FilePicker.pickFile();
    if (picked == null) return [];
    final path = picked.path;
    if (path == null || path.isEmpty) return [];
    return [File(path).uri.toString()];
  }

  void _navigateToPath(String path) {
    final target = '${widget.baseUrl}$path';
    setState(() {
      _hasConnectionError = false;
    });
    _controller.loadRequest(Uri.parse(target));
  }

  Future<void> _scanNewServerQr() async {
    final scannedUrl = await Navigator.of(context).push<String>(
      MaterialPageRoute(
        builder: (_) => const QrServerScanScreen(),
      ),
    );
    if (!mounted || scannedUrl == null || scannedUrl.isEmpty) return;

    final info = await LanDiscoveryService.pingServer(
      scannedUrl,
      timeout: const Duration(seconds: 4),
    );
    if (!mounted) return;

    final targetUrl = info?.url ?? scannedUrl;
    final targetName = info?.schoolName ?? widget.schoolName;
    if (info != null) {
      await LanDiscoveryService.saveServer(info);
    } else {
      await LanDiscoveryService.saveServerUrlOnly(targetUrl);
    }
    if (!mounted) return;

    Navigator.of(context).pushAndRemoveUntil(
      MaterialPageRoute(
        builder: (_) => PortalWebViewScreen(
          baseUrl: targetUrl,
          schoolName: targetName,
        ),
      ),
      (route) => false,
    );
  }

  void _openServerMenu() {
    showModalBottomSheet<void>(
      context: context,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Center(
                child: Container(
                  width: 42,
                  height: 4,
                  margin: const EdgeInsets.only(bottom: 12),
                  decoration: BoxDecoration(
                    color: Colors.grey.shade300,
                    borderRadius: BorderRadius.circular(10),
                  ),
                ),
              ),
              Row(
                children: [
                  ClipRRect(
                    borderRadius: BorderRadius.circular(10),
                    child: Image.asset(
                      'assets/images/sms_logo.png',
                      width: 44,
                      height: 44,
                      fit: BoxFit.cover,
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          widget.schoolName,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontWeight: FontWeight.w800,
                            fontSize: 15.5,
                            color: Color(0xFF1A365D),
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          'Connected PC: ${widget.baseUrl}',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontSize: 12,
                            color: Color(0xFF64748B),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const Divider(height: 22),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: () async {
                        Navigator.pop(ctx);
                        if (await _controller.canGoBack()) {
                          await _controller.goBack();
                        }
                      },
                      icon: const Icon(Icons.arrow_back_rounded, size: 18),
                      label: const Text('Back'),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: () async {
                        Navigator.pop(ctx);
                        if (await _controller.canGoForward()) {
                          await _controller.goForward();
                        }
                      },
                      icon: const Icon(Icons.arrow_forward_rounded, size: 18),
                      label: const Text('Forward'),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: () {
                        Navigator.pop(ctx);
                        _controller.reload();
                      },
                      icon: const Icon(Icons.refresh_rounded, size: 18),
                      label: const Text('Reload'),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              ListTile(
                leading: const Icon(Icons.camera_alt_rounded, color: Color(0xFF0F766E)),
                title: const Text('Open Mobile Photo Studio'),
                subtitle: const Text('Fast camera photo uploads for Students & Teachers'),
                onTap: () {
                  Navigator.pop(ctx);
                  _navigateToPath('/mobile-photos/');
                },
              ),
              ListTile(
                leading: const Icon(Icons.qr_code_scanner_rounded, color: Color(0xFF047857)),
                title: const Text('Scan Teacher QR Attendance'),
                onTap: () {
                  Navigator.pop(ctx);
                  _navigateToPath('/teachers/attendance/scan/');
                },
              ),
              ListTile(
                leading: const Icon(Icons.qr_code_2_rounded, color: Color(0xFF0F766E)),
                title: const Text('Scan School PC QR Code'),
                subtitle: const Text('Connect instantly by scanning the web QR code'),
                onTap: () {
                  Navigator.pop(ctx);
                  _scanNewServerQr();
                },
              ),
              ListTile(
                leading: const Icon(Icons.wifi_tethering_rounded, color: Color(0xFFB45309)),
                title: const Text('Change School PC Wi-Fi IP'),
                subtitle: const Text('Switch or auto-find the PC on Wi-Fi'),
                onTap: () {
                  Navigator.pop(ctx);
                  Navigator.of(context).push(
                    MaterialPageRoute(
                      builder: (_) => ServerSetupScreen(
                        initialUrl: widget.baseUrl,
                        allowBack: true,
                      ),
                    ),
                  );
                },
              ),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _handleBackNavigation() async {
    if (await _controller.canGoBack()) {
      await _controller.goBack();
      return;
    }
    final now = DateTime.now();
    if (_lastBackPressed == null ||
        now.difference(_lastBackPressed!) > const Duration(seconds: 2)) {
      _lastBackPressed = now;
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Press back again to exit School Management System (SMS)'),
            duration: Duration(seconds: 2),
          ),
        );
      }
      return;
    }
    if (mounted) {
      Navigator.of(context).maybePop();
    }
  }

  @override
  Widget build(BuildContext context) {
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) {
          _handleBackNavigation();
        }
      },
      child: Scaffold(
        backgroundColor: const Color(0xFFF7FAFC),
        body: SafeArea(
          child: Column(
            children: [
              // Thin top loading progress bar
              if (_loadProgress > 0 && _loadProgress < 1.0)
                LinearProgressIndicator(
                  value: _loadProgress,
                  minHeight: 3,
                  backgroundColor: const Color(0xFFE2E8F0),
                  valueColor: const AlwaysStoppedAnimation<Color>(
                    Color(0xFF2B6CB0),
                  ),
                ),

              // Main WebView or Friendly Offline Error Screen
              Expanded(
                child: _hasConnectionError
                    ? _buildOfflineView()
                    : WebViewWidget(controller: _controller),
              ),
            ],
          ),
        ),
        bottomNavigationBar: NavigationBar(
          height: 64,
          backgroundColor: Colors.white,
          indicatorColor: const Color(0xFFDBEAFE),
          selectedIndex: _selectedNavIndex,
          onDestinationSelected: (index) {
            if (index == 4) {
              _openServerMenu();
              return;
            }
            setState(() {
              _selectedNavIndex = index;
            });
            switch (index) {
              case 0:
                _navigateToPath('/');
                break;
              case 1:
                _navigateToPath('/students/');
                break;
              case 2:
                _navigateToPath('/mobile-photos/');
                break;
              case 3:
                _navigateToPath('/teachers/');
                break;
            }
          },
          destinations: const [
            NavigationDestination(
              icon: Icon(Icons.dashboard_outlined),
              selectedIcon: Icon(Icons.dashboard_rounded, color: Color(0xFF1A365D)),
              label: 'Home',
            ),
            NavigationDestination(
              icon: Icon(Icons.people_outline_rounded),
              selectedIcon: Icon(Icons.people_rounded, color: Color(0xFF1A365D)),
              label: 'Students',
            ),
            NavigationDestination(
              icon: Icon(Icons.camera_alt_outlined, color: Color(0xFF0F766E)),
              selectedIcon: Icon(Icons.camera_alt_rounded, color: Color(0xFF0F766E)),
              label: 'Photos',
            ),
            NavigationDestination(
              icon: Icon(Icons.badge_outlined),
              selectedIcon: Icon(Icons.badge_rounded, color: Color(0xFF1A365D)),
              label: 'Teachers',
            ),
            NavigationDestination(
              icon: Icon(Icons.tune_rounded),
              label: 'Menu',
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildOfflineView() {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              padding: const EdgeInsets.all(20),
              decoration: const BoxDecoration(
                color: Color(0xFFFEF2F2),
                shape: BoxShape.circle,
              ),
              child: const Icon(
                Icons.wifi_off_rounded,
                size: 52,
                color: Color(0xFFDC2626),
              ),
            ),
            const SizedBox(height: 18),
            const Text(
              'Cannot Reach School PC',
              style: TextStyle(
                fontSize: 19,
                fontWeight: FontWeight.w800,
                color: Color(0xFF1E293B),
              ),
            ),
            const SizedBox(height: 8),
            Text(
              'Address: $_currentUrl\n${_errorDescription.isNotEmpty ? _errorDescription : "Make sure your phone is on the same Wi-Fi and the School Management server is running on the computer."}',
              textAlign: TextAlign.center,
              style: const TextStyle(
                fontSize: 13,
                color: Color(0xFF64748B),
                height: 1.45,
              ),
            ),
            const SizedBox(height: 20),
            Wrap(
              spacing: 12,
              runSpacing: 10,
              alignment: WrapAlignment.center,
              children: [
                ElevatedButton.icon(
                  onPressed: () {
                    setState(() {
                      _hasConnectionError = false;
                    });
                    _controller.loadRequest(
                      Uri.parse(
                        _currentUrl.isNotEmpty ? _currentUrl : widget.baseUrl,
                      ),
                    );
                  },
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFF1A365D),
                    foregroundColor: Colors.white,
                  ),
                  icon: const Icon(Icons.refresh_rounded),
                  label: const Text('Retry'),
                ),
                ElevatedButton.icon(
                  onPressed: _scanNewServerQr,
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFF0F766E),
                    foregroundColor: Colors.white,
                  ),
                  icon: const Icon(Icons.qr_code_scanner_rounded),
                  label: const Text('Scan PC QR Code'),
                ),
                OutlinedButton.icon(
                  onPressed: () {
                    Navigator.of(context).push(
                      MaterialPageRoute(
                        builder: (_) => ServerSetupScreen(
                          initialUrl: widget.baseUrl,
                          allowBack: true,
                        ),
                      ),
                    );
                  },
                  icon: const Icon(Icons.wifi_find_rounded),
                  label: const Text('Change / Auto-Find PC IP'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
