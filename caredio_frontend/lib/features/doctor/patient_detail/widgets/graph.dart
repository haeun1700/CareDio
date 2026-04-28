import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'dart:math';

class Graph extends StatelessWidget {
  final List<HrvData> data;
  final String label;
  final List<double> Function(HrvData) valueSelector;

  const Graph({
    super.key,
    required this.data,
    required this.label,
    required this.valueSelector,
  });

  double _calcMaxY(double maxVal) {
    if (maxVal <= 0) return 10;

    final range = maxVal;
    double unit;
    if (range > 500)
      unit = 50;
    else if (range > 100)
      unit = 10;
    else if (range > 10)
      unit = 5;
    else if (range > 1)
      unit = 1;
    else
      unit = 0.1;
    return (maxVal / unit).ceil() * unit;
  }

  double _calcMinY(double minVal) {
    if (minVal <= 0) return 0;
    double unit;
    if (minVal > 500)
      unit = 50;
    else if (minVal > 100)
      unit = 10;
    else if (minVal > 10)
      unit = 5;
    else if (minVal > 1)
      unit = 1;
    else
      unit = 0.1;
    return (minVal / unit).floor() * unit;
  }

  double _calcHeight(double minVal, double maxVal) {
    final range = maxVal - minVal;
    if (range > 100) return 400;
    if (range > 50) return 300;
    return 200;
  }

  @override
  Widget build(BuildContext context) {
    final values = data.map((d) => valueSelector(d).first).toList();
    final maxVal = values.reduce(max);
    final minVal = values.reduce(min);
    final maxY = _calcMaxY(maxVal);
    final height = _calcHeight(minVal, maxVal);

    final spots = data.asMap().entries.map((e) {
      return FlSpot(e.key.toDouble(), valueSelector(e.value).first);
    }).toList();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(fontWeight: FontWeight.bold)),
        const SizedBox(height: 8),
        SizedBox(
          height: height,
          child: LineChart(
            LineChartData(
              minY: _calcMinY(minVal),
              maxY: _calcMaxY(maxVal),
              lineBarsData: [
                LineChartBarData(
                  spots: spots,
                  isCurved: false,
                  // isCurved: true,
                  // preventCurveOverShooting: true,
                  color: Colors.blue,
                  dotData: const FlDotData(show: false),
                ),
              ],
              titlesData: FlTitlesData(
                bottomTitles: AxisTitles(
                  sideTitles: SideTitles(
                    showTitles: true,
                    interval: 5,
                    getTitlesWidget: (value, _) {
                      final idx = value.toInt();
                      if (idx < 0 || idx >= data.length) return const Text('');
                      return Text(
                        data[idx].interval.split('~').first,
                        style: const TextStyle(fontSize: 10),
                      );
                    },
                  ),
                ),
                leftTitles: AxisTitles(
                  sideTitles: SideTitles(
                    showTitles: true,
                    reservedSize: 50,
                    interval: (_calcMaxY(maxVal) - _calcMinY(minVal)) / 5,
                    getTitlesWidget: (value, _) {
                      return Text(
                        value % 1 == 0
                            ? value.toInt().toString()
                            : value.toStringAsFixed(1),
                        style: const TextStyle(fontSize: 10),
                      );
                    },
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
