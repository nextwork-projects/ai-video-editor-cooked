import React from 'react';
import {AbsoluteFill, Composition, registerRoot, useCurrentFrame} from 'remotion';

const Smoke = () => {
  const frame = useCurrentFrame();
  return <AbsoluteFill style={{backgroundColor: '#222222', justifyContent: 'center'}}>
    <div style={{height: 160, width: 160, backgroundColor: '#eeeeee',
      transform: `translateX(${80 + frame * 24}px)`}} />
  </AbsoluteFill>;
};

registerRoot(() => <Composition id="OfflineSmoke" component={Smoke}
  durationInFrames={30} fps={30} width={1080} height={1920} />);
