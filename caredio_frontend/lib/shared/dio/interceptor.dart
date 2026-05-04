import 'package:dio/dio.dart';

class CustomInterceptor extends Interceptor {
  @override
  void onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    print('[REQ] ${options.method} ${options.path}');

    //TODO: 실제로는 저장된 토큰을 가져와야 함

    final token = 'ACCESS_TOKEN';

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
