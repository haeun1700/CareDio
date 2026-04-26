import 'package:caredio_frontend/features/doctor/layout/desktop_layout.dart';
import 'package:flutter/material.dart';
import '../widgets/patient_card.dart';
import 'package:go_router/go_router.dart';

class PatientListScreen extends StatefulWidget {
  const PatientListScreen({super.key});

  @override
  State<PatientListScreen> createState() => _PatientListScreenState();
}

class _PatientListScreenState extends State<PatientListScreen> {
  String query = '';

  @override
  Widget build(BuildContext context) {
    const double cardWidth = 220;
    const double spacing = 16;
    final maxWidth = (cardWidth * 4) + (spacing * 3);

    final criticalPatients = List.generate(
      4,
      (i) => {'id': 'c$i', 'name': '중요환자${i + 1}'},
    );

    final normalPatients = List.generate(
      20,
      (i) => {'id': 'n$i', 'name': '환자${i + 1}'},
    );

    // ⭐ 검색 필터
    final filteredCritical = criticalPatients
        .where((p) => (p['name'] as String).contains(query))
        .toList();

    final filteredNormal = normalPatients
        .where((p) => (p['name'] as String).contains(query))
        .toList();

    final hasCritical = filteredCritical.isNotEmpty;
    final hasNormal = filteredNormal.isNotEmpty;
    final hasAny = hasCritical || hasNormal;

    return DesktopLayout(
      child: Column(
        children: [
          // ✅ 리스트 영역
          Expanded(
            child: hasAny
                ? SingleChildScrollView(
                    child: Center(
                      child: ConstrainedBox(
                        constraints: BoxConstraints(maxWidth: maxWidth),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            // ✅ 검색바 (같은 컨테이너 안으로 이동)
                            Padding(
                              padding: const EdgeInsets.symmetric(vertical: 16),
                              child: TextField(
                                onChanged: (value) {
                                  setState(() {
                                    query = value;
                                  });
                                },
                                decoration: InputDecoration(
                                  hintText: '환자 이름 검색',
                                  prefixIcon: const Icon(Icons.search),
                                  border: OutlineInputBorder(
                                    borderRadius: BorderRadius.circular(8),
                                  ),
                                ),
                              ),
                            ),

                            if (hasCritical) ...[
                              const _SectionTitle(title: '중요 환자'),
                              _PatientGrid(
                                patients: filteredCritical,
                                isCritical: true,
                              ),
                              const SizedBox(height: 32),
                            ],

                            if (hasNormal) ...[
                              const _SectionTitle(title: '전체 환자'),
                              _PatientGrid(patients: filteredNormal),
                            ],
                          ],
                        ),
                      ),
                    ),
                  )
                : const _EmptyView(),
          ),
        ],
      ),
    );
  }
}

class _PatientGrid extends StatelessWidget {
  final List<Map<String, String>> patients;
  final bool isCritical;

  const _PatientGrid({required this.patients, this.isCritical = false});

  @override
  Widget build(BuildContext context) {
    const double cardWidth = 220;
    const double spacing = 16;

    // ⭐ 4개 기준 최대 width 계산
    final maxWidth = (cardWidth * 4) + (spacing * 3);

    return Center(
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: maxWidth), // ⭐ 핵심
        child: Wrap(
          spacing: spacing,
          runSpacing: spacing,
          children: patients.map((p) {
            final name = p['name']!;
            final id = p['id']!;

            return SizedBox(
              width: cardWidth,
              child: PatientCard(
                name: name, // ✅ String
                isCritical: isCritical,
                onTap: () {
                  final path = '/patients/$id';
                  print('이동 경로: $path');
                  context.goNamed('detail', pathParameters: {'id': id});
                },
              ),
            );
          }).toList(),
        ),
      ),
    );
  }
}

class _SectionTitle extends StatelessWidget {
  final String title;

  const _SectionTitle({required this.title});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Align(
        alignment: Alignment.center,
        child: Text(
          title,
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
        ),
      ),
    );
  }
}

class _EmptyView extends StatelessWidget {
  const _EmptyView();

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: const [
          Icon(Icons.person_off, size: 48, color: Colors.grey),
          SizedBox(height: 8),
          Text('환자가 없습니다', style: TextStyle(color: Colors.grey)),
        ],
      ),
    );
  }
}
