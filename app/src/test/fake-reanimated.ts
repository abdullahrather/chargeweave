// The parts of react-native-reanimated the screens use, without animation, for tests. View is
// exported both ways, because a module filled in with these has no __esModule mark, so its default
// import is the module itself.
import { View } from 'react-native';

export default { View };
export { View };
export const useAnimatedStyle = <T>(style: () => T): T => style();
export const withTiming = <T>(value: T): T => value;
export const useReducedMotion = () => false;
