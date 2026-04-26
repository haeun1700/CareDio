import 'package:flutter/material.dart';

class DesktopLayout extends StatelessWidget {
  final Widget child;

  const DesktopLayout({super.key, required this.child});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        // ⭐ 왼쪽: 유저 정보
        leadingWidth: 200,
        backgroundColor: Colors.white,
        leading: const Padding(
          padding: EdgeInsets.only(left: 4),
          child: Center(
            child: Text(
              'user_id', // TODO: 실제 유저 아이디
              style: TextStyle(fontSize: 14),
            ),
          ),
        ),

        // ⭐ 오른쪽: 로그아웃
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 16),
            child: TextButton(
              onPressed: () {
                // TODO: 로그아웃 로직
              },
              child: const Text('로그아웃'),
            ),
          ),
        ],
      ),

      body: child,
    );
  }
}
