import 'package:dio/dio.dart';
import 'package:caredio_frontend/shared/dio/interceptor.dart';

final dio =
    Dio(
        BaseOptions(
          baseUrl: 'https://api.ssafywte.site',
          connectTimeout: 5000,
          receiveTimeout: 5000,
        ),
      )
      ..interceptors.add(CustomInterceptor())
      ..interceptors.add(
        LogInterceptor(requestHeader: true, responseBody: true),
      );
