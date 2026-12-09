import 'package:material_ui/material_ui.dart';

import 'screens/portal_webview_screen.dart';
import 'screens/server_setup_screen.dart';
import 'services/lan_discovery_service.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const SchoolManagementMobileApp());
}

class SchoolManagementMobileApp extends StatelessWidget {
  const SchoolManagementMobileApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'School Management System (SMS)',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF1A365D),
          brightness: Brightness.light,
        ),
        useMaterial3: true,
      ),
      home: const _AppBootstrapScreen(),
    );
  }
}

class _AppBootstrapScreen extends StatefulWidget {
  const _AppBootstrapScreen();

  @override
  State<_AppBootstrapScreen> createState() => _AppBootstrapScreenState();
}

class _AppBootstrapScreenState extends State<_AppBootstrapScreen> {
  @override
  void initState() {
    super.initState();
    _bootstrap();
  }

  Future<void> _bootstrap() async {
    final savedUrl = await LanDiscoveryService.loadSavedServerUrl();
    final savedName = await LanDiscoveryService.loadSavedSchoolName();
    if (!mounted) return;

    if (savedUrl != null && savedUrl.isNotEmpty) {
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(
          builder: (_) => PortalWebViewScreen(
            baseUrl: savedUrl,
            schoolName: savedName,
          ),
        ),
      );
    } else {
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(
          builder: (_) => const ServerSetupScreen(),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF1A365D),
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ClipRRect(
              borderRadius: BorderRadius.circular(24),
              child: Image.asset(
                'assets/images/sms_logo.png',
                width: 108,
                height: 108,
                fit: BoxFit.cover,
              ),
            ),
            const SizedBox(height: 18),
            const Text(
              'School Management System',
              style: TextStyle(
                color: Colors.white,
                fontSize: 20,
                fontWeight: FontWeight.w800,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              'SMS Mobile Portal',
              style: TextStyle(
                color: Colors.white.withValues(alpha: 0.8),
                fontSize: 13.5,
                fontWeight: FontWeight.w600,
                letterSpacing: 0.8,
              ),
            ),
            const SizedBox(height: 22),
            const CircularProgressIndicator(color: Colors.white),
          ],
        ),
      ),
    );
  }
}
