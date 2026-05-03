import 'package:caredio_frontend/features/patient/ecg_history/screens/ecg_history_screen.dart';
import 'package:caredio_frontend/features/patient/layout/mobile_layout.dart';
import 'package:caredio_frontend/features/patient/scv_upload/screens/csv_upload_screen.dart';
import 'package:caredio_frontend/features/patient/setting/screens/setting_screen.dart';
import 'package:flutter/material.dart';

class PatientRootTab extends StatefulWidget {
  const PatientRootTab({super.key});

  @override
  State<PatientRootTab> createState() => _PatientRootTabState();
}

class _PatientRootTabState extends State<PatientRootTab>
    with SingleTickerProviderStateMixin {
  late TabController controller;

  int currentIndex = 0;

  @override
  void initState() {
    super.initState();

    controller = TabController(length: 3, vsync: this);
  }

  @override
  void dispose() {
    controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MobileLayout(
      appBar: AppBar(
        title: Text(
          currentIndex == 0
              ? "ECG History"
              : currentIndex == 1
              ? "전송"
              : "설정",
        ),
        backgroundColor: Colors.white,
      ),
      child: TabBarView(
        physics: NeverScrollableScrollPhysics(),
        controller: controller,
        children: const [
          EcgHistoryScreen(),
          CsvUploadScreen(),
          SettingScreen(),
        ],
      ),
      bottomNavigationBar: SizedBox(
        height: 70,
        child: BottomNavigationBar(
          backgroundColor: Colors.white,
          selectedItemColor: Color(0xFF6D28D9),
          unselectedItemColor: Colors.grey,
          selectedFontSize: 10,
          unselectedFontSize: 10,
          type: BottomNavigationBarType.fixed,
          onTap: (int index) {
            setState(() {
              currentIndex = index;
              controller.animateTo(index);
            });
          },
          currentIndex: currentIndex,
          items: const [
            BottomNavigationBarItem(icon: Icon(Icons.history), label: '기록'),
            BottomNavigationBarItem(icon: Icon(Icons.upload_file), label: '전송'),
            BottomNavigationBarItem(icon: Icon(Icons.settings), label: '설정'),
          ],
        ),
      ),
    );
  }
}
