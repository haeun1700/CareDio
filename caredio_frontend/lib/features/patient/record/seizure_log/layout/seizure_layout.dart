import 'package:caredio_frontend/theme/app_colors.dart';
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
        backgroundColor: AppColors.pptBackground,
        title: Text(title),
        leading: onBack != null
            ? IconButton(onPressed: onBack, icon: const Icon(Icons.arrow_back))
            : null,
      ),

      body: Container(
        color: AppColors.pptBackground,
        child: SafeArea(
          child: Column(
            children: [
              // progress
              LinearProgressIndicator(
                value: currentStep / totalSteps,
                color: AppColors.pptMain,
                backgroundColor: AppColors.pptSubLightBlue,
              ),

              Container(
                color: AppColors.pptBackground,
                child: Expanded(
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
              ),

              Container(
                color: AppColors.pptBackground,
                child: Padding(
                  padding: const EdgeInsets.all(24),
                  child: SizedBox(
                    width: double.infinity,
                    child: FilledButton(
                      style: FilledButton.styleFrom(
                        backgroundColor: AppColors.pptMain,
                      ),
                      onPressed: canProceed ? onNext : null,
                      child: Text(currentStep == 6 ? '추가' : '다음'),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
