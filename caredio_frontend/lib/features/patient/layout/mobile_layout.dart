import 'package:flutter/material.dart';

class MobileLayout extends StatelessWidget {
  final Widget child;
  final Widget? bottomNavigationBar;
  final PreferredSizeWidget? appBar;

  const MobileLayout({
    super.key,
    required this.child,
    this.bottomNavigationBar,
    this.appBar,
  });

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Padding(padding: const EdgeInsets.only(top: 40), child: child),
      bottomNavigationBar: bottomNavigationBar,
    );
  }
}
