import 'package:caredio_frontend/features/auth/screens/login_screen.dart';
import 'package:caredio_frontend/features/doctor/patient_list/screens/patient_list_screen.dart';
import 'package:go_router/go_router.dart';


final GoRouter appRouter = GoRouter(
  initialLocation: '/',
  routes: [
    GoRoute(path: '/', builder: (context, state) => const LoginScreen()),
    GoRoute(
      path: '/patients',
      builder: (context, state) => const PatientListScreen(),
    ),
  ],
);
