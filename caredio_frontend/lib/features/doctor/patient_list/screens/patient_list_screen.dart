import 'package:flutter/material.dart';

class PatientListScreen extends StatelessWidget {
  const PatientListScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final patients = ['김민준', '이지은', '박상현']; // TODO: API 연결

    return Scaffold(
      body: patients.isEmpty
          ? const Center(child: Text('환자가 없습니다'))
          : ListView.builder(
              itemCount: patients.length,
              itemBuilder: (context, index) {
                return ListTile(title: Text('환자 ${index + 1}'));
              },
            ),
    );
  }
}
