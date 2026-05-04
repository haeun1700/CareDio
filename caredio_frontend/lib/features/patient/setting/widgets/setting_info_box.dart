import 'package:flutter/material.dart';

class SettingInfoBox extends StatelessWidget {
  final Widget child;
  const SettingInfoBox({super.key, required this.child});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(15),
      decoration: BoxDecoration(
        border: Border.all(width: 1),
        borderRadius: BorderRadius.circular(8),
      ),
      child: child,
    );
  }
}
