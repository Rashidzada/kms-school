import 'package:flutter_test/flutter_test.dart';
import 'package:kms_mobile_app/services/lan_discovery_service.dart';

void main() {
  test('normalizeBaseUrl normalizes bare IP, port, and trailing slashes', () {
    expect(
      LanDiscoveryService.normalizeBaseUrl('192.168.100.7'),
      'http://192.168.100.7:8000',
    );
    expect(
      LanDiscoveryService.normalizeBaseUrl('http://192.168.100.7:8000/'),
      'http://192.168.100.7:8000',
    );
    expect(
      LanDiscoveryService.normalizeBaseUrl('192.168.1.50:8080/'),
      'http://192.168.1.50:8080',
    );
    expect(
      LanDiscoveryService.normalizeBaseUrl(
        'http://192.168.100.7:8000/mobile-connect/download-apk/',
      ),
      'http://192.168.100.7:8000',
    );
    expect(
      LanDiscoveryService.normalizeBaseUrl(
        'http://10.52.11.63:8000/mobile-photos/',
      ),
      'http://10.52.11.63:8000',
    );
  });
}
