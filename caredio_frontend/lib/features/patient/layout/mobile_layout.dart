import 'package:flutter/material.dart';

class MobileLayout extends StatelessWidget {
  final Widget child;
  final Widget? bottomNavigationBar;
  const MobileLayout({
    super.key,
    required this.child,
    this.bottomNavigationBar,
  });

  @override
  Widget build(BuildContext context) {
    return Scaffold(body: child, bottomNavigationBar: bottomNavigationBar);
  }
}
