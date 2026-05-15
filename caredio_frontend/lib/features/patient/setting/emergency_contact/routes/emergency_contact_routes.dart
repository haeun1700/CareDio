import 'package:caredio_frontend/features/patient/setting/emergency_contact/screens/emergency_contact_create_screen.dart';
import 'package:go_router/go_router.dart';

final List<RouteBase> emergencyContactRoutes = [
  GoRoute(
    path: '/emergency-contact/create',
    builder: (context, state) => const EmergencyContactCreateScreen(),
  ),
];
