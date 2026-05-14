import 'package:flutter/material.dart';

class MedicationDiaryEntryDetailScreen extends StatefulWidget {
  final int medicineId;
  const MedicationDiaryEntryDetailScreen({super.key, required this.medicineId});

  @override
  State<MedicationDiaryEntryDetailScreen> createState() =>
      _MedicationDiaryEntryDetailScreenState();
}

class _MedicationDiaryEntryDetailScreenState
    extends State<MedicationDiaryEntryDetailScreen> {
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(child: Text('MedicationDiaryEntryDetailScreen')),
    );
  }
}
