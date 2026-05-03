import 'dart:io';

import 'package:caredio_frontend/features/doctor/layout/desktop_layout.dart';
import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:caredio_frontend/features/doctor/patient_detail/widgets/graph.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

Future<({List<HrvData> data, List<String> headers})>
pickAndParseHrvCsv() async {
  final result = await FilePicker.pickFiles(
    type: FileType.custom,
    allowedExtensions: ['csv', 'txt'],
  );
  if (result == null) return (data: <HrvData>[], headers: <String>[]);

  final file = File(result.files.single.path!);
  final lines = await file.readAsLines();

  final headers = lines.first.split(',').sublist(4).cast<String>();

  final data = lines
      .skip(1)
      .where((line) => line.trim().isNotEmpty)
      .map((line) => HrvData.fromRow(line.split(',')))
      .toList()
      .cast<HrvData>();

  return (data: data, headers: headers);
}

class PatientDetailScreen extends StatelessWidget {
  final String patientId;

  const PatientDetailScreen({super.key, required this.patientId});

  @override
  Widget build(BuildContext context) {
    return DesktopLayout(
      child: Container(
        color: Color(0xFFF9F9F9),
        child: DefaultTabController(
          length: 2,
          child: Column(
            children: [
              Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 16,
                  vertical: 40,
                ),
                child: Row(
                  children: [
                    IconButton(
                      icon: const Icon(
                        Icons.arrow_back,
                        color: Color(0xFF005FAA),
                      ),
                      onPressed: () => context.pop(),
                    ),
                    Text(
                      'Back to patients',
                      style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.bold,
                        color: Color(0xFF005FAA),
                      ),
                    ),
                    const SizedBox(width: 32),
                    Text(
                      '환자 이름 ($patientId)',
                      style: const TextStyle(
                        fontSize: 20,
                        fontWeight: FontWeight.bold,
                      ),
                    ),

                    const Spacer(),
                    Container(
                      width: 200,
                      height: 40,
                      padding: const EdgeInsets.all(4),
                      decoration: BoxDecoration(
                        color: Color(0xFFE8E8E8),
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: TabBar(
                        indicator: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(8),
                        ),
                        labelColor: Color(0xFF005FAA),
                        unselectedLabelColor: Colors.grey,
                        indicatorSize: TabBarIndicatorSize.tab,
                        dividerColor: Colors.transparent,
                        tabs: [
                          Tab(text: 'Live'),
                          Tab(text: 'Past'),
                        ],
                      ),
                    ),
                  ],
                ),
              ),

              Expanded(
                child: TabBarView(children: [_CurrentView(), _HistoryView()]),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _CurrentView extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    // TODO: 실제 데이터 연결
    final bool hasData = false;
    final String lastMeasured = '2026-04-25 14:32';

    if (!hasData) {
      return EmptyState(message: '현재 측정 데이터가 없습니다\n마지막 측정: $lastMeasured');
    }

    return const Center(child: Text('실시간 그래프 영역'));
  }
}

class _HistoryView extends StatefulWidget {
  @override
  State<_HistoryView> createState() => _HistoryViewState();
}

class _HistoryViewState extends State<_HistoryView> {
  List<HrvData> _data = [];
  List<String> _headers = [];

  String getUnit(String label) {
    switch (label) {
      case 'MeanNN':
      case 'SDNN':
      case 'RMSSD':
      case 'SD1':
      case 'SD2':
        return '$label (단위 : ms)';

      case 'pNN50':
      case 'pNN20':
        return '$label (단위 : %)';

      case 'LF':
      case 'HF':
        return '$label (단위 : ms²)';

      default:
        return label; // 무단위
    }
  }

  Future<void> _loadCsv() async {
    final result = await pickAndParseHrvCsv();
    setState(() {
      _data = result.data;
      _headers = result.headers;
    });
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        FilterBar(onLoadCsv: _loadCsv),
        Expanded(
          child: _data.isEmpty
              ? const EmptyState(message: '분석 이력이 없습니다')
              : ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    for (int i = 0; i < _headers.length; i++) ...[
                      Graph(
                        data: _data,
                        label: getUnit(_headers[i]),
                        valueSelector: (d) => [d.values[i]],
                      ),
                      const SizedBox(height: 24),
                    ],
                  ],
                ),
        ),
      ],
    );
  }
}

class FilterBar extends StatelessWidget {
  final VoidCallback onLoadCsv;

  const FilterBar({super.key, required this.onLoadCsv});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Row(
        children: [
          ElevatedButton(
            onPressed: () {
              // TODO: DatePicker
            },
            child: const Text('날짜 선택'),
          ),

          ElevatedButton(
            onPressed: onLoadCsv,
            child: const Text('CSV 파일 불러오기(임시)'),
          ),
        ],
      ),
    );
  }
}

class EmptyState extends StatelessWidget {
  final String message;

  const EmptyState({super.key, required this.message});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.show_chart, size: 48, color: Colors.grey),
          const SizedBox(height: 8),
          Text(
            message,
            textAlign: TextAlign.center,
            style: const TextStyle(color: Colors.grey),
          ),
        ],
      ),
    );
  }
}
