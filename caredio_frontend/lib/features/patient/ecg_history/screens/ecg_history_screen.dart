import 'package:flutter/material.dart';

class EcgHistoryScreen extends StatelessWidget {
  const EcgHistoryScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Expanded(
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: List.generate(10, (index) {
              return Card(
                margin: const EdgeInsets.symmetric(vertical: 8),
                child: ListTile(
                  leading: const Icon(Icons.history),
                  title: Text("ECG Record ${index + 1}"),
                  subtitle: Text("Date: 2024-06-${index + 1}"),
                  trailing: const Icon(Icons.arrow_forward_ios),
                  onTap: () {},
                ),
              );
            }),
          ),
        ),
      ],
    );
  }
}
