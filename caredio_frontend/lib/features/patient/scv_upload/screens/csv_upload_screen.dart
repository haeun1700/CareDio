import 'package:flutter/material.dart';

class CsvUploadScreen extends StatelessWidget {
  const CsvUploadScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(16.0),
      child: Column(
        children: [
          ElevatedButton.icon(
            style: ElevatedButton.styleFrom(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            ),
            onPressed: () {
              // TODO: Handle CSV upload logic here
            },
            icon: const Icon(Icons.upload_file),
            label: const Text("Choose File"),
          ),
          const SizedBox(height: 20),
          Text(
            "ECG-2026-04-29.csv",
            style: TextStyle(fontSize: 16, color: Colors.grey[600]),
          ),
          const SizedBox(height: 20),
          OutlinedButton(
            onPressed: () {},
            child: const Text("start"),
            style: OutlinedButton.styleFrom(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            ),
          ),
        ],
      ),
    );
  }
}
