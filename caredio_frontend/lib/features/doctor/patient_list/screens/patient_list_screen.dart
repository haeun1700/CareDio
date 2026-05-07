import 'package:caredio_frontend/features/doctor/layout/desktop_layout.dart';
import 'package:caredio_frontend/shared/dio/dio_client.dart';
import 'package:flutter/material.dart';
import '../widgets/patient_card.dart';
import 'package:go_router/go_router.dart';

Future<dynamic> fetchPatientLists() async {
  try {
    // 실제 API 구조에 맞게 patientId를 쿼리 파라미터로 전달
    final response = await dio.get('/api/v1/assignments');
    return response.data;
  } catch (e) {
    print('Error fetching data: $e');
    return null;
  }
}

class PatientListScreen extends StatefulWidget {
  const PatientListScreen({super.key});

  @override
  State<PatientListScreen> createState() => _PatientListScreenState();
}

class _PatientListScreenState extends State<PatientListScreen> {
  String query = '';
  List<dynamic> serverPatients = [];
  bool isLoading = true;

  @override
  void initState() {
    super.initState();
    // 화면에 진입하자마자 딱 한 번 실행
    _loadData();
  }

  void _loadData() async {
    setState(() => isLoading = true);

    final result = await fetchPatientLists();

    if (result != null && result['status'] == 'success') {
      setState(() {
        // API 구조에 따라 data -> items 리스트를 추출합니다.
        serverPatients = result['data']['items'];
        isLoading = false;
      });
    } else {
      setState(() => isLoading = false);
      print('데이터를 불러오는데 실패했습니다.');
    }
  }

  @override
  Widget build(BuildContext context) {
    const double cardWidth = 220;
    const double spacing = 16;
    final maxWidth = (cardWidth * 4) + (spacing * 3);

    final criticalPatients = List.generate(
      4,
      (i) => {'id': 'c$i', 'name': '중요환자${i + 1}'},
    );

    final filteredCritical = criticalPatients
        .where((p) => (p['name'] as String).contains(query))
        .toList();

    final filteredNormal = serverPatients
        .where((p) {
          final name = p['name']?.toString().toLowerCase() ?? '';
          return name.contains(query.toLowerCase());
        })
        .map(
          (p) => {
            'id': p['patient_id'].toString(),
            'name': p['name'].toString(),
          },
        )
        .toList();

    return DesktopLayout(
      child: Container(
        color: const Color(0xFFF9F9F9),
        child: isLoading
            ? const Center(child: CircularProgressIndicator())
            : LayoutBuilder(
                builder: (context, constraints) {
                  return SingleChildScrollView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    child: ConstrainedBox(
                      constraints: BoxConstraints(
                        minHeight: constraints.maxHeight,
                      ),
                      // [변경 포인트 1] Center 대신 Align을 사용하여 상단 중앙에 배치
                      child: Align(
                        alignment: Alignment.topCenter,
                        child: ConstrainedBox(
                          constraints: BoxConstraints(maxWidth: maxWidth),
                          child: Padding(
                            // 상단 여백을 주어 너무 붙지 않게 조절
                            padding: const EdgeInsets.symmetric(vertical: 40),
                            child: Column(
                              // [변경 포인트 2] 위에서부터 쌓이도록 설정
                              mainAxisAlignment: MainAxisAlignment.start,
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                // 타이틀 섹션
                                Padding(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 16,
                                  ),
                                  child: Column(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.start,
                                    children: const [
                                      Text(
                                        'Patient Overview',
                                        style: TextStyle(
                                          fontSize: 40,
                                          fontWeight: FontWeight.bold,
                                        ),
                                      ),
                                      Text(
                                        'Priority status monitoring',
                                        style: TextStyle(color: Colors.grey),
                                      ),
                                    ],
                                  ),
                                ),

                                const SizedBox(height: 40),

                                if (filteredCritical.isNotEmpty) ...[
                                  Row(
                                    children: [
                                      Icon(
                                        Icons.priority_high,
                                        color: Colors.red,
                                      ),
                                      SizedBox(width: 6),
                                      Text(
                                        'Important Patients',
                                        style: TextStyle(
                                          fontSize: 18,
                                          fontWeight: FontWeight.bold,
                                          color: Colors.red,
                                        ),
                                      ),
                                    ],
                                  ),

                                  const SizedBox(height: 12),
                                  _PatientGrid(
                                    patients: filteredCritical,
                                    isCritical: true,
                                  ),
                                  const SizedBox(height: 32),
                                ] else if (!isLoading) // 로딩 중이 아닌데 데이터가 없는 경우만 표시
                                  const Padding(
                                    padding: EdgeInsets.symmetric(
                                      vertical: 100,
                                    ), // 적절한 여백
                                    child: _EmptyView(),
                                  ),
                                const SizedBox(height: 20),
                                Padding(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 8,
                                  ),
                                  child: Row(
                                    mainAxisAlignment:
                                        MainAxisAlignment.spaceBetween,
                                    children: [
                                      const Row(
                                        children: [
                                          Icon(Icons.groups),
                                          SizedBox(width: 6),
                                          Text(
                                            'All Patients',
                                            style: TextStyle(
                                              fontSize: 18,
                                              fontWeight: FontWeight.bold,
                                            ),
                                          ),
                                        ],
                                      ),

                                      SizedBox(
                                        width: 250,
                                        height: 40,
                                        child: TextField(
                                          decoration: InputDecoration(
                                            hintText: 'Search patients...',
                                            prefixIcon: const Icon(
                                              Icons.search,
                                            ),
                                            contentPadding:
                                                const EdgeInsets.symmetric(
                                                  vertical: 0,
                                                ),
                                            border: OutlineInputBorder(
                                              borderRadius:
                                                  BorderRadius.circular(8),
                                            ),
                                          ),
                                        ),
                                      ),
                                    ],
                                  ),
                                ),

                                const SizedBox(height: 10),
                                const Divider(),
                                const SizedBox(height: 20),

                                // 2. 환자 목록 또는 EmptyView 표시
                                if (filteredNormal.isNotEmpty)
                                  _PatientGrid(patients: filteredNormal)
                                else if (!isLoading) // 로딩 중이 아닌데 데이터가 없는 경우만 표시
                                  const Padding(
                                    padding: EdgeInsets.symmetric(
                                      vertical: 100,
                                    ), // 적절한 여백
                                    child: _EmptyView(),
                                  ),

                                const SizedBox(height: 50),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                  );
                },
              ),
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
    final maxWidth = (cardWidth * 4) + (spacing * 3);

    return Align(
      alignment: Alignment.centerLeft,
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: maxWidth),
        child: Wrap(
          spacing: spacing,
          runSpacing: spacing,
          children: patients.map((p) {
            final name = p['name']!;
            final id = p['id']!;

            return SizedBox(
              width: cardWidth,
              child: PatientCard(
                name: name,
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
