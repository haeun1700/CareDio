import 'dart:ui';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

class DesktopLayout extends StatelessWidget {
  final Widget child;

  const DesktopLayout({super.key, required this.child});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        leadingWidth: 100,
        backgroundColor: Colors.white,
        elevation: 0,
        leading: const Padding(
          padding: EdgeInsets.only(left: 4),
          child: Center(
            child: Text(
              'user_id', // TODO: 실제 유저 아이디
              style: TextStyle(fontSize: 14, color: Colors.black87),
            ),
          ),
        ),

        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 16),
            child: TextButton.icon(
              onPressed: () {
                _showLogoutDialog(context);
              },
              icon: const Icon(Icons.logout),
              label: const Text('Logout'),
              style: ButtonStyle(
                foregroundColor: MaterialStateProperty.resolveWith<Color>((
                  states,
                ) {
                  if (states.contains(MaterialState.hovered)) {
                    return Colors.redAccent; // hover 시
                  }
                  return const Color(0xFF64748B); // 기본 색
                }),
                overlayColor: MaterialStateProperty.all(Colors.transparent),
              ),
            ),
          ),
        ],
      ),

      body: child,
    );
  }

  void _showLogoutDialog(BuildContext context) {
    showDialog(
      context: context,
      barrierDismissible: true,
      builder: (BuildContext context) {
        return BackdropFilter(
          filter: ImageFilter.blur(sigmaX: 5, sigmaY: 5),
          child: AlertDialog(
            contentPadding: const EdgeInsets.fromLTRB(24, 20, 24, 0),
            title: const Row(
              children: [
                Icon(Icons.logout, color: Colors.redAccent),
                SizedBox(width: 10),
                Text('로그아웃'),
              ],
            ),
            content: const Text('현재 세션을 종료하고\n로그인 화면으로 이동하시겠습니까?'),
            actions: [
              TextButton(
                onPressed: () => Navigator.of(context).pop(), // 창 닫기
                child: const Text('취소', style: TextStyle(color: Colors.grey)),
              ),
              ElevatedButton(
                onPressed: () {
                  // TODO: 토큰 삭제 등 로그아웃 로직
                  Navigator.of(context).pop();
                  context.go('/');
                },
                style: ElevatedButton.styleFrom(
                  backgroundColor: Colors.redAccent,
                  foregroundColor: Colors.white,
                ),
                child: const Text('확인'),
              ),
            ],
          ),
        );
      },
    );
  }
}
