#include "TSSAmbience.h"
#include "TSSDayNight.h"
#include "TSSStoreLayout.h"
#include "TSSStoreShell.h"
#include "Components/AudioComponent.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundWave.h"

namespace
{
	// Essential Ambience SFX clips (the pack's folder really is spelled "Pubilc_Place").
	const TCHAR* DayBedClip = TEXT("City/Ambience_Suburbs_1");
	const TCHAR* DayBirdsClip = TEXT("Pubilc_Place/Ambience_Park_2_Birds_Wind");
	const TCHAR* NightClip = TEXT("City/Ambience_Suburban_Night_Crickets_Traffic_1");
	const TCHAR* RoomClip = TEXT("Room/Ambience_RomeTone_1");

	// Loudness of each layer at full weight.
	constexpr float DayBedVolume = 0.55f, DayBirdsVolume = 0.3f, NightVolume = 0.6f, RoomVolume = 0.35f;
	constexpr float IndoorOutdoorLevel = 0.2f;   // what is left of the street once inside

	USoundWave* LoadClip(const TCHAR* Clip)
	{
		const FString Name = FPaths::GetBaseFilename(Clip);
		const FString Path = FString::Printf(TEXT("/Game/Essential_Ambience_SK/WAV/%s.%s"), Clip, *Name);
		USoundWave* Wave = LoadObject<USoundWave>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (Wave) Wave->bLooping = true;   // the pack ships these as one-shots; as beds they loop seamlessly
		return Wave;
	}
}

ATSSAmbience::ATSSAmbience()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.1f;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	DayBed = Layer(TEXT("DayBed"));
	DayBirds = Layer(TEXT("DayBirds"));
	NightBed = Layer(TEXT("NightBed"));
	RoomTone = Layer(TEXT("RoomTone"));
}

UAudioComponent* ATSSAmbience::Layer(const TCHAR* Name)
{
	UAudioComponent* A = CreateDefaultSubobject<UAudioComponent>(Name);
	A->SetupAttachment(GetRootComponent());
	A->bAutoActivate = false;
	A->bAllowSpatialization = false;   // a bed all round the listener, not a point in the world
	A->bIsUISound = false;
	return A;
}

void ATSSAmbience::BeginPlay()
{
	Super::BeginPlay();
	const TPair<UAudioComponent*, const TCHAR*> Beds[] = { { DayBed, DayBedClip }, { DayBirds, DayBirdsClip }, { NightBed, NightClip }, { RoomTone, RoomClip } };
	for (const auto& L : Beds)
	{
		if (USoundWave* Wave = LoadClip(L.Value))
		{
			L.Key->SetSound(Wave);
			L.Key->SetVolumeMultiplier(0.f);
			L.Key->Play(FMath::FRandRange(0.f, 10.f));   // start part-way in so the layers do not loop in step
			bHasSounds = true;
		}
	}
	static const FName DayTag(TEXT("TSSDaySound"));
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (!It->ActorHasTag(DayTag)) continue;
		TArray<UAudioComponent*> Comps;
		It->GetComponents(Comps);
		for (UAudioComponent* C : Comps) DaySounds.Add(C);
	}
	// Start at the right mix rather than fading in from silence.
	if (const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0)) Indoor = IsInsideShop(GetWorld(), P->GetActorLocation()) ? 1.f : 0.f;
	for (TActorIterator<ATSSDayNight> It(GetWorld()); It; ++It) { Night = It->IsNight() ? 1.f : 0.f; break; }
}

bool ATSSAmbience::IsInsideShop(const UWorld* World, const FVector& Point)
{
	for (TActorIterator<ATSSStoreShell> It(World); It; ++It)
	{
		using namespace TSSStoreLayout;
		const int32 Stage = It->GetStage();
		const FVector L = It->GetActorTransform().InverseTransformPosition(Point);
		const float Back = BackX(Stage) - (It->IsStockroomOpen() ? ATSSStoreShell::StockDepth + 20.f : 0.f);
		return L.X > Back && L.X < FrontX && FMath::Abs(L.Y) < HalfWidth(Stage) && L.Z < 400.f;
	}
	return false;
}

void ATSSAmbience::Tick(float Dt)
{
	Super::Tick(Dt);
	for (const TWeakObjectPtr<UAudioComponent>& C : DaySounds)
	{
		if (C.IsValid()) C->SetVolumeMultiplier(0.8f * (1.f - Night));   // nobody works the roads at night
	}
	if (!bHasSounds) return;
	const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0);
	const float WantIndoor = (P && IsInsideShop(GetWorld(), P->GetActorLocation())) ? 1.f : 0.f;
	float WantNight = Night;
	for (TActorIterator<ATSSDayNight> It(GetWorld()); It; ++It) { WantNight = It->IsNight() ? 1.f : 0.f; break; }
	Indoor = FMath::FInterpConstantTo(Indoor, WantIndoor, Dt, 1.f / 1.2f);   // through the door in about a second
	Night = FMath::FInterpConstantTo(Night, WantNight, Dt, 1.f / 6.f);       // dusk and dawn take a few seconds

	const float Out = FMath::Lerp(1.f, IndoorOutdoorLevel, Indoor);
	DayBed->SetVolumeMultiplier(DayBedVolume * (1.f - Night) * Out);
	DayBirds->SetVolumeMultiplier(DayBirdsVolume * (1.f - Night) * Out);
	NightBed->SetVolumeMultiplier(NightVolume * Night * Out);
	RoomTone->SetVolumeMultiplier(RoomVolume * Indoor);
}
