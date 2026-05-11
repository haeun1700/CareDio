import 'dart:math';

import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

class Graph extends StatelessWidget {
  final List<HrvData> data;
  final String featureKey;

  const Graph({super.key, required this.data, required this.featureKey});

  @override
  Widget build(BuildContext context) {
    // null 제거 후 spots 생성 (X = 경과 초)
    final base = data.first.measuredAt;

    final spots = data.where((p) => p.features[featureKey] != null).map((p) {
      final x = p.measuredAt.difference(base).inSeconds.toDouble();
      final y = p.features[featureKey]!;
      return FlSpot(x, y);
    }).toList();

    if (spots.isEmpty) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            getUnitLabel(featureKey),
            style: const TextStyle(fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 8),
          const Text('데이터 없음', style: TextStyle(color: Colors.grey)),
        ],
      );
    }

    final ys = spots.map((s) => s.y).toList();
    final minY = ys.reduce(min);
    final maxY = ys.reduce(max);
    final padding = (maxY - minY) == 0 ? 1.0 : (maxY - minY) * 0.1;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          getUnitLabel(featureKey),
          style: const TextStyle(fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 8),
        SizedBox(
          height: 200,
          child: LineChart(
            LineChartData(
              minX: 0,
              maxX: spots.last.x,
              minY: minY - padding,
              maxY: maxY + padding,
              lineBarsData: [
                LineChartBarData(
                  spots: spots,
                  isCurved: false,
                  color: Colors.blue,
                  dotData: const FlDotData(show: false),
                  belowBarData: BarAreaData(
                    show: true,
                    color: Colors.blue.withOpacity(0.1),
                  ),
                ),
              ],
              titlesData: FlTitlesData(
                bottomTitles: AxisTitles(
                  axisNameWidget: const Text(
                    '경과 시간 (초)',
                    style: TextStyle(fontSize: 11),
                  ),
                  axisNameSize: 20,
                  sideTitles: SideTitles(
                    showTitles: true,
                    getTitlesWidget: (v, m) {
                      if (v == m.min || v == m.max) {
                        return const SizedBox.shrink();
                      }
                      return Text(
                        v.toInt().toString(),
                        style: const TextStyle(fontSize: 10),
                      );
                    },
                  ),
                ),
                leftTitles: AxisTitles(
                  sideTitles: SideTitles(
                    showTitles: true,
                    reservedSize: 52,
                    getTitlesWidget: (v, _) => Text(
                      v.toStringAsFixed(1),
                      style: const TextStyle(fontSize: 10),
                    ),
                  ),
                ),
                topTitles: const AxisTitles(
                  sideTitles: SideTitles(showTitles: false),
                ),
                rightTitles: const AxisTitles(
                  sideTitles: SideTitles(showTitles: false),
                ),
              ),
              gridData: const FlGridData(show: true),
              borderData: FlBorderData(show: true),
            ),
          ),
        ),
      ],
    );
  }
}

String getUnitLabel(String label) {
  switch (label) {
    case 'MeanNN':
    case 'SDNN':
    case 'RMSSD':
    case 'SD1':
    case 'SD2':
      return '$label (ms)';

    case 'pNN50':
    case 'pNN20':
      return '$label (%)';

    case 'LF':
    case 'HF':
      return '$label (ms²)';

    default:
      return label;
  }
}
