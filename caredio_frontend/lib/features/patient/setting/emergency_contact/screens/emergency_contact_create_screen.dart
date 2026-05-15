import 'package:flutter/material.dart';

class EmergencyContactCreateScreen extends StatefulWidget {
  const EmergencyContactCreateScreen({super.key});

  @override
  State<EmergencyContactCreateScreen> createState() =>
      _EmergencyContactCreateScreenState();
}

class _EmergencyContactCreateScreenState
    extends State<EmergencyContactCreateScreen> {
  @override
  Widget build(BuildContext context) {
    return Scaffold(body: Center(child: Text('비상연락망 등록')));
  }
}
