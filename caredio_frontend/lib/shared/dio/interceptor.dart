import 'package:caredio_frontend/features/auth/auth_token.dart';
import 'package:dio/dio.dart';
import 'package:jwt_decoder/jwt_decoder.dart';

class CustomInterceptor extends Interceptor {
  final Dio dio;

  CustomInterceptor(this.dio);

  @override
  void onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    await refreshIfNeeded();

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

  @override
  void onError(DioError err, ErrorInterceptorHandler handler) async {
    print('[ERR] ${err.response?.statusCode}');

    // refresh 요청 자체는 제외
    if (err.requestOptions.path.contains('/protocol/openid-connect/token')) {
      return handler.next(err);
    }

    if (err.response?.statusCode == 401) {
      try {
        final refreshToken = AuthToken.instance.refreshToken;

        final response = await Dio().post(
          'https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/token',

          data: {
            'grant_type': 'refresh_token',
            'client_id': 'oceansbio-windows',
            'refresh_token': refreshToken,
          },

          options: Options(contentType: Headers.formUrlEncodedContentType),
        );

        final newAccessToken = response.data['access_token'];
        final newRefreshToken = response.data['refresh_token'];

        // 둘 다 갱신
        AuthToken.instance.setTokens(
          access: newAccessToken,
          refresh: newRefreshToken,
        );

        // 원래 요청에 새 토큰 적용
        err.requestOptions.headers['Authorization'] = 'Bearer $newAccessToken';

        // 실패 요청 재시도
        final cloneReq = await dio.fetch(err.requestOptions);

        return handler.resolve(cloneReq);
      } catch (e) {
        print('refresh 실패: $e');

        AuthToken.instance.accessToken = null;
        AuthToken.instance.refreshToken = null;

        return handler.next(err);
      }
    }

    return handler.next(err);
  }

  Future<void> refreshIfNeeded() async {
    final token = AuthToken.instance.accessToken;

    if (token == null) return;

    final isExpired = JwtDecoder.isExpired(token);

    // exp까지 남은 시간
    final remainingTime = JwtDecoder.getRemainingTime(token);

    print('남은 시간: $remainingTime');

    // 1분 이하 남으면 refresh
    if (isExpired || remainingTime.inMinutes < 1) {
      final refreshToken = AuthToken.instance.refreshToken;

      final response = await Dio().post(
        'https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/token',

        data: {
          'grant_type': 'refresh_token',
          'client_id': 'oceansbio-windows',
          'refresh_token': refreshToken,
        },

        options: Options(contentType: Headers.formUrlEncodedContentType),
      );

      final newAccessToken = response.data['access_token'];
      final newRefreshToken = response.data['refresh_token'];

      AuthToken.instance.setTokens(
        access: newAccessToken,
        refresh: newRefreshToken,
      );

      print('토큰 갱신 완료');
    }
  }
}
