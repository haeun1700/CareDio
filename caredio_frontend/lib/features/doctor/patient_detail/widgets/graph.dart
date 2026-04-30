import 'dart:math';

import 'package:caredio_frontend/features/doctor/model/patient_detail_model.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

class Graph extends StatelessWidget {
  final List<HrvData> data;
  final String label;
  final List<double> Function(HrvData) valueSelector;
  final bool startFromZero;

  const Graph({
    super.key,
    required this.data,
    required this.label,
    required this.valueSelector,
    this.startFromZero = false,
  });

  // "0~5" → (0.0, 5.0)
  (double, double) _parseInterval(String interval) {
    final parts = interval.split('~');
    final start = double.tryParse(parts[0].trim()) ?? 0;
    final end = parts.length > 1
        ? (double.tryParse(parts[1].trim()) ?? start + 5)
        : start + 5;
    return (start, end);
  }

  // 1.3→2, 8→10, 45→50, 130→200
  double _niceMax(double value) {
    if (value <= 0) return 10;
    final magnitude = pow(10, (log(value) / ln10).floor()).toDouble();
    final normalized = value / magnitude;
    double nice;
    if (normalized <= 1.0)
      nice = 1;
    else if (normalized <= 2.0)
      nice = 2;
    else if (normalized <= 5.0)
      nice = 5;
    else
      nice = 10;
    return nice * magnitude;
  }

  double _niceInterval(double range, int targetTicks) {
    final rough = range / targetTicks;
    if (rough <= 0) return 1;
    final magnitude = pow(10, (log(rough) / ln10).floor()).toDouble();
    final normalized = rough / magnitude;
    double nice;
    if (normalized < 1.5)
      nice = 1;
    else if (normalized < 3.5)
      nice = 2;
    else if (normalized < 7.5)
      nice = 5;
    else
      nice = 10;
    return nice * magnitude;
  }

  // interval 단위로 내림/올림
  double _snapFloor(double value, double interval) =>
      (value / interval).floor() * interval;

  double _snapCeil(double value, double interval) =>
      (value / interval).ceil() * interval;

  // 총 측정 시간에 따라 X 레이블 간격 결정
  double _xLabelInterval(double totalMinutes) {
    if (totalMinutes > 180) return 60;
    if (totalMinutes > 60) return 30;
    if (totalMinutes > 30) return 15;
    if (totalMinutes > 10) return 10;
    return 5;
  }

  double _chartHeight(double maxY) {
    if (maxY > 200) return 420;
    if (maxY > 100) return 350;
    if (maxY > 50) return 280;
    return 220;
  }

  double _niceFloor(double value) {
    if (value <= 0) return 0;
    final magnitude = pow(10, (log(value) / ln10).floor()).toDouble();
    final normalized = value / magnitude;
    double nice;
    if (normalized < 2.0)
      nice = 1;
    else if (normalized < 5.0)
      nice = 2;
    else
      nice = 5;
    return nice * magnitude;
  }

  @override
  Widget build(BuildContext context) {
    if (data.isEmpty) return const SizedBox.shrink();

    final values = data.map((d) => valueSelector(d).first).toList();
    final rawMin = values.reduce(min);
    final rawMax = values.reduce(max);
    final range = rawMax - rawMin;

    final interval = _niceInterval(range == 0 ? rawMax : range, 5);

    final minY = startFromZero ? 0.0 : _snapFloor(rawMin, interval);
    final maxY = _snapCeil(rawMax, interval);
    // maxY == minY 방어 (모든 값이 같을 때)
    final safeMaxY = maxY == minY ? minY + interval * 5 : maxY;

    final useDecimal = interval < 1; // 소수점 단위일 때만 .1 표시

    // 구간 중간값을 x 좌표로 → "0~5" 데이터는 x=2.5에 찍힘
    final spots = data.map((d) {
      final (start, end) = _parseInterval(d.interval);
      return FlSpot((start + end) / 2, valueSelector(d).first);
    }).toList();

    final (firstStart, _) = _parseInterval(data.first.interval);
    final (_, lastEnd) = _parseInterval(data.last.interval);
    final xRange = lastEnd - firstStart;
    final totalDuration = lastEnd - firstStart;
    final xInterval = _niceInterval(xRange, 6);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(fontWeight: FontWeight.bold)),
        const SizedBox(height: 8),
        SizedBox(
          height: _chartHeight(maxY),
          child: LineChart(
            LineChartData(
              minX: firstStart,
              maxX: lastEnd,
              minY: minY,
              maxY: safeMaxY,

              lineTouchData: LineTouchData(
                // ✅ 여기
                touchTooltipData: LineTouchTooltipData(
                  getTooltipItems: (touchedSpots) {
                    return touchedSpots.map((spot) {
                      final d = data[spot.spotIndex];
                      final value = valueSelector(d).first;

                      return LineTooltipItem(
                        '${d.interval}\n${value}',
                        const TextStyle(color: Colors.white),
                      );
                    }).toList();
                  },
                ),
              ),
              lineBarsData: [
                LineChartBarData(
                  spots: spots,
                  isCurved: false,
                  color: Colors.blue,
                  dotData: const FlDotData(show: false),
                ),
              ],
              titlesData: FlTitlesData(
                bottomTitles: AxisTitles(
                  axisNameWidget: const Padding(
                    padding: EdgeInsets.only(top: 4),
                    child: Text('시간 (분)', style: TextStyle(fontSize: 11)),
                  ),
                  axisNameSize: 22,
                  sideTitles: SideTitles(
                    showTitles: true,
                    interval: xInterval,
                    getTitlesWidget: (value, meta) {
                      // fl_chart가 minX/maxX 끝에 자동으로 레이블을 붙이므로 제거
                      if (value == meta.min || value == meta.max) {
                        return const SizedBox.shrink();
                      }
                      return Text(
                        value.toInt().toString(),
                        style: const TextStyle(fontSize: 10),
                      );
                    },
                  ),
                ),
                leftTitles: AxisTitles(
                  sideTitles: SideTitles(
                    showTitles: true,
                    reservedSize: 52,
                    interval: interval,
                    getTitlesWidget: (value, _) {
                      final text = useDecimal
                          ? value.toStringAsFixed(1)
                          : value.toInt().toString();
                      return Text(
                        text,
                        style: const TextStyle(fontSize: 10),
                        textAlign: TextAlign.right,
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
