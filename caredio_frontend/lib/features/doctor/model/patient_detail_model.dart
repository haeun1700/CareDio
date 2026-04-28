class HrvData {
  final String interval;
  final List<double> values;

  HrvData({required this.interval, required this.values});

  factory HrvData.fromRow(List<String> cols) {
    double parse(String v) => double.tryParse(v.trim()) ?? 0.0;
    return HrvData(
      interval: cols[0].trim(),
      values: cols.sublist(4).map(parse).toList(),
    );
  }
}
