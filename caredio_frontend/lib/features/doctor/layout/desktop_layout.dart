import 'dart:ui'; // ⭐ BackdropFilter를 쓰기 위해 꼭 필요합니다.
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart'; // 뒤로가기를 위해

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
        elevation: 0, // 앱바 밑 그림자 제거 (깔끔하게)
        leading: const Padding(
          padding: EdgeInsets.only(left: 4),
          child: Center(
            child: Text(
              'user_id', // TODO: 실제 유저 아이디
              style: TextStyle(fontSize: 14, color: Colors.black87),
            ),
          ),
        ),

        // ⭐ 오른쪽: 로그아웃
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 16),
            child: TextButton(
              onPressed: () {
                // 👈 로그아웃 알림창 호출
                _showLogoutDialog(context);
              },
              child: const Text(
                '로그아웃',
                style: TextStyle(color: Colors.redAccent),
              ),
            ),
          ),
        ],
      ),

      body: child,
    );
  }

  // ============================================
  // 👈 블러 효과가 포함된 로그아웃 알림창 함수
  // ============================================
  void _showLogoutDialog(BuildContext context) {
    showDialog(
      context: context,
      barrierDismissible: true, // 배경 클릭 시 닫기 허용
      // ⭐ 핵심: 배경을 커스텀하게 그립니다.
      builder: (BuildContext context) {
        return BackdropFilter(
          // ⭐ 블러 효과 적용 (숫자가 높을수록 더 흐려짐)
          filter: ImageFilter.blur(sigmaX: 5, sigmaY: 5),
          child: AlertDialog(
            // 데스크톱에서는 너비를 약간 제한하는 것이 보기 좋습니다.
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
                  Navigator.of(context).pop(); // 다이얼로그 닫기
                  context.go('/'); // 로그인 페이지로 이동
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
