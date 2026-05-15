import 'package:flutter/material.dart';

class EmergencyContactDetailScreen extends StatefulWidget {
  const EmergencyContactDetailScreen({super.key});

  @override
  State<EmergencyContactDetailScreen> createState() =>
      _EmergencyContactDetailScreenState();
}

class _EmergencyContactDetailScreenState
    extends State<EmergencyContactDetailScreen> {
  @override
  Widget build(BuildContext context) {
    return Scaffold(body: Center(child: Text('비상연락망 수정/삭제')));
  }
}
