import 'package:caredio_frontend/features/patient/ecg_history/screens/ecg_history_screen.dart';
import 'package:caredio_frontend/features/patient/help/screens/help_screen.dart';
import 'package:caredio_frontend/features/patient/layout/mobile_layout.dart';
import 'package:caredio_frontend/features/patient/csv_upload/screens/csv_upload_screen.dart';
import 'package:caredio_frontend/features/patient/record/screens/record_screen.dart';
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

    controller = TabController(length: 4, vsync: this);
  }

  @override
  void dispose() {
    controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MobileLayout(
      child: TabBarView(
        physics: NeverScrollableScrollPhysics(),
        controller: controller,
        children: const [
          HelpScreen(),
          RecordScreen(),
          CsvUploadScreen(),
          SettingScreen(),
        ],
      ),
      bottomNavigationBar: BottomNavigationBar(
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
          BottomNavigationBarItem(
            icon: Icon(Icons.notifications_active),
            label: '도움',
          ),
          BottomNavigationBarItem(icon: Icon(Icons.menu_book), label: '일지'),
          BottomNavigationBarItem(icon: Icon(Icons.upload_file), label: '전송'),
          BottomNavigationBarItem(icon: Icon(Icons.settings), label: '설정'),
        ],
      ),
    );
  }
}
