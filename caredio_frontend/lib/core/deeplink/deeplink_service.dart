import 'package:app_links/app_links.dart';

class DeepLinkService {
  static final _appLinks = AppLinks();

  static void init({
    required Future<void> Function(String code) onCodeReceived,
  }) {
    _appLinks.uriLinkStream.listen((uri) async {
      if (uri == null) return;

      final code = uri.queryParameters['code'];
      if (code == null) return;

      try {
        await onCodeReceived(code);
      } catch (e) {
        print('DeepLink error: $e');
      }
    });
  }
}
