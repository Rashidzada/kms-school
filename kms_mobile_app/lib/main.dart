import 'package:material_ui/material_ui.dart';

import 'screens/portal_webview_screen.dart';
import 'screens/server_setup_screen.dart';
import 'services/lan_discovery_service.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const KmsSchoolMobileApp());
}

class KmsSchoolMobileApp extends StatelessWidget {
  const KmsSchoolMobileApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'KMS School Portal',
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
    return const Scaffold(
      backgroundColor: Color(0xFF1A365D),
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.school_rounded, color: Colors.white, size: 56),
            SizedBox(height: 16),
            Text(
              'KMS School Portal',
              style: TextStyle(
                color: Colors.white,
                fontSize: 20,
                fontWeight: FontWeight.w800,
              ),
            ),
            SizedBox(height: 18),
            CircularProgressIndicator(color: Colors.white),
          ],
        ),
      ),
    );
  }
}
