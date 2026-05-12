class SeizureLogModel {
  DateTime? dateTime;
  String? seizureType;
  String? detail;
  String? description;

  SeizureLogModel({
    this.dateTime,
    this.seizureType,
    this.detail,
    this.description,
  });

  Map<String, dynamic> toJson() {
    return {
      'dateTime': dateTime?.toIso8601String(),
      'seizureType': seizureType,
      'detail': detail,
      'description': description,
    };
  }
}
