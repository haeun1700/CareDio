import 'package:dio/dio.dart';
import 'interceptor.dart';

final dio = Dio(
  BaseOptions(
    baseUrl: 'http://localhost:8001',
    connectTimeout: 5000,
    receiveTimeout: 5000,
  ),
);
// ..interceptors.add(CustomInterceptor());
