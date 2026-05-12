class SeizureLogModel {
  DateTime? dateTime;
  int? duration;
  String? seizureType;
  String? detail;
  String? description;

  SeizureLogModel({
    this.dateTime,
    this.duration,
    this.seizureType,
    this.detail,
    this.description,
  });

  Map<String, dynamic> toJson() {
    return {
      'dateTime': dateTime?.toIso8601String(),
      'duration': duration,
      'seizureType': seizureType,
      'detail': detail,
      'description': description,
    };
  }
}
