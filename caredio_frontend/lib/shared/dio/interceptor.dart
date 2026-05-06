import 'package:caredio_frontend/features/auth/auth_token.dart';
import 'package:dio/dio.dart';

class CustomInterceptor extends Interceptor {
  @override
  void onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    print('[REQ] ${options.method} ${options.path}');

    final token = AuthToken.instance.accessToken;

    if (token != null) {
      options.headers['Authorization'] = 'Bearer $token';
    }

    return handler.next(options);
  }

  @override
  void onResponse(Response response, ResponseInterceptorHandler handler) {
    print('[RES] ${response.statusCode} ${response.requestOptions.path}');
    return handler.next(response);
  }
}
