
import 'package:flutter/material.dart';



class LoginMobile extends StatelessWidget {
  const LoginMobile({super.key});

  @override
  Widget build(BuildContext context) {
      return Scaffold(
        backgroundColor: Colors.white,
        body: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Image.asset('assets/images/logo.png', width: 150),
              const SizedBox(height: 16), // 간격
              Text(
                'caredio mobile',
                style: Theme.of(context).textTheme.headlineLarge,
              ),
            ],
          ),
        ),
      );
    }
  }

