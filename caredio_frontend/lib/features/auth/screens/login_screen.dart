import 'package:flutter/material.dart';

import 'login_mobile.dart';
import 'login_desktop.dart';

class LoginScreen extends StatelessWidget {
  const LoginScreen({super.key});

  @override
  Widget build(BuildContext context) {
    if (MediaQuery.of(context).size.width > 600) {
      return const LoginDesktop();
    } else {
      return const LoginMobile();
    }
  }
}