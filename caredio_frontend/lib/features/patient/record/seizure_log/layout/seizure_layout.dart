import 'package:flutter/material.dart';

class SeizureLayout extends StatelessWidget {
  final Widget child;
  final String title;
  final String header;
  final int currentStep;
  final int totalSteps;
  final VoidCallback? onNext;
  final VoidCallback? onBack;
  final bool canProceed;

  const SeizureLayout({
    super.key,
    required this.child,
    required this.header,
    required this.title,
    required this.currentStep,
    required this.totalSteps,
    this.onNext,
    this.onBack,
    this.canProceed = true,
  });

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(title),
        leading: onBack != null
            ? IconButton(onPressed: onBack, icon: const Icon(Icons.arrow_back))
            : null,
      ),

      body: SafeArea(
        child: Column(
          children: [
            // progress
            LinearProgressIndicator(value: currentStep / totalSteps),

            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(24),
                child: Column(
                  children: [
                    Center(
                      child: Text(
                        header,
                        style: TextStyle(
                          fontSize: 22,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ),
                    child,
                  ],
                ),
              ),
            ),

            Padding(
              padding: const EdgeInsets.all(24),
              child: SizedBox(
                width: double.infinity,
                child: FilledButton(
                  onPressed: canProceed ? onNext : null,
                  child: Text(currentStep == 6 ? '추가' : '다음'),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
