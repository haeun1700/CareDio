import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/seizure_log_model.dart';

class SeizureLogNotifier extends StateNotifier<SeizureLogModel> {
  SeizureLogNotifier() : super(SeizureLogModel());

  void setDateTime(DateTime value) {
    state = SeizureLogModel(
      dateTime: value,
      seizureType: state.seizureType,
      detail: state.detail,
      description: state.description,
    );
  }

  void setSeizureType(String value) {
    state = SeizureLogModel(
      dateTime: state.dateTime,
      seizureType: value,
      detail: state.detail,
      description: state.description,
    );
  }

  void setDetail(String value) {
    state = SeizureLogModel(
      dateTime: state.dateTime,
      seizureType: state.seizureType,
      detail: value,
      description: state.description,
    );
  }

  void setDescription(String value) {
    state = SeizureLogModel(
      dateTime: state.dateTime,
      seizureType: state.seizureType,
      detail: state.detail,
      description: value,
    );
  }

  void reset() {
    state = SeizureLogModel();
  }
}

final seizureLogProvider =
    StateNotifierProvider<SeizureLogNotifier, SeizureLogModel>(
      (ref) => SeizureLogNotifier(),
    );
