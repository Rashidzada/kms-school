import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

class ServerInfo {
  final String url;
  final String schoolName;
  final String shortName;
  final String tagline;

  const ServerInfo({
    required this.url,
    required this.schoolName,
    required this.shortName,
    required this.tagline,
  });
}

class LanDiscoveryService {
  static const String _prefServerUrl = 'kms_server_url';
  static const String _prefSchoolName = 'kms_school_name';
  static const String defaultServerHint = 'http://192.168.100.7:8000';

  /// Clean and normalize user-entered IP or URL into `http://ip:port` (no trailing slash).
  static String normalizeBaseUrl(String raw) {
    var trimmed = raw.trim();
    if (trimmed.isEmpty) return '';
    if (!trimmed.startsWith('http://') && !trimmed.startsWith('https://')) {
      trimmed = 'http://$trimmed';
    }
    while (trimmed.endsWith('/')) {
      trimmed = trimmed.substring(0, trimmed.length - 1);
    }
    final uri = Uri.tryParse(trimmed);
    if (uri == null || uri.host.isEmpty) {
      return trimmed;
    }
    if (!uri.hasPort) {
      return '${uri.scheme}://${uri.host}:8000';
    }
    return '${uri.scheme}://${uri.host}:${uri.port}';
  }

  static Future<String?> loadSavedServerUrl() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_prefServerUrl);
  }

  static Future<String> loadSavedSchoolName() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_prefSchoolName) ?? 'School Management System (SMS)';
  }

  static Future<void> saveServer(ServerInfo info) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefServerUrl, info.url);
    await prefs.setString(_prefSchoolName, info.schoolName);
  }

  static Future<void> saveServerUrlOnly(String url) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefServerUrl, normalizeBaseUrl(url));
  }

  /// Verify a KMS Django server via `/api/mobile/ping/`.
  static Future<ServerInfo?> pingServer(
    String rawUrl, {
    Duration timeout = const Duration(seconds: 3),
  }) async {
    final baseUrl = normalizeBaseUrl(rawUrl);
    if (baseUrl.isEmpty) return null;

    try {
      final uri = Uri.parse('$baseUrl/api/mobile/ping/');
      final response = await http.get(uri).timeout(timeout);
      if (response.statusCode == 200) {
        final decoded = jsonDecode(response.body);
        if (decoded is Map<String, dynamic> && decoded['status'] == 'ok') {
          return ServerInfo(
            url: baseUrl,
            schoolName:
                (decoded['school_name'] as String?)?.trim().isNotEmpty == true
                    ? decoded['school_name'] as String
                    : 'School Management System (SMS)',
            shortName: (decoded['short_name'] as String?) ?? 'SMS',
            tagline: (decoded['tagline'] as String?) ?? '',
          );
        }
      }
    } catch (_) {
      // Unreachable or not a KMS server
    }
    return null;
  }

  /// Return local IPv4 subnets active on this Android device (e.g. `192.168.100`).
  static Future<List<String>> _getDeviceSubnets() async {
    final subnets = <String>{};
    try {
      final interfaces = await NetworkInterface.list(
        type: InternetAddressType.IPv4,
        includeLoopback: false,
      );
      for (final iface in interfaces) {
        for (final addr in iface.addresses) {
          final ip = addr.address;
          if (ip.startsWith('127.') || ip.startsWith('169.254.')) continue;
          final parts = ip.split('.');
          if (parts.length == 4) {
            subnets.add('${parts[0]}.${parts[1]}.${parts[2]}');
          }
        }
      }
    } catch (_) {}
    return subnets.toList();
  }

  /// Scan the phone's Wi-Fi LAN `/24` subnet in parallel batches to automatically
  /// locate the School PC running KMS on [port].
  static Future<ServerInfo?> discoverSchoolServer({
    int port = 8000,
    void Function(String status)? onProgress,
  }) async {
    final subnets = await _getDeviceSubnets();
    if (subnets.isEmpty) {
      onProgress?.call('No active Wi-Fi network detected.');
      return null;
    }

    for (final subnet in subnets) {
      onProgress?.call('Scanning Wi-Fi $subnet.1 – $subnet.254 on port $port...');
      const batchSize = 32;
      for (var start = 1; start <= 254; start += batchSize) {
        final end = (start + batchSize - 1).clamp(1, 254);
        final futures = <Future<ServerInfo?>>[];
        for (var host = start; host <= end; host++) {
          final candidate = 'http://$subnet.$host:$port';
          futures.add(
            pingServer(
              candidate,
              timeout: const Duration(milliseconds: 900),
            ),
          );
        }
        final results = await Future.wait(futures);
        for (final found in results) {
          if (found != null) {
            return found;
          }
        }
      }
    }

    return null;
  }
}
